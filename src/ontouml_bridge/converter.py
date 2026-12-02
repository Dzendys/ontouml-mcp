"""OntoUML Bridge - High-Level Converter & Packaging Utilities

Provides bidirectional conversion functions between OpenPonk `.opp` archives,
OMG UML 2.5 / XMI (`model.xml`), STON diagrams, and the AI-readable OUML DSL.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .dsl import format_dsl, parse_dsl
from .model import OntoUMLModel
from .ston_builder import build_ston
from .ston_parser import apply_ston_to_model
from .xmi_builder import build_xmi
from .xmi_parser import parse_xmi


def load_opp(opp_path: str) -> OntoUMLModel:
    """Load an OpenPonk `.opp` project file into an OntoUMLModel."""
    with zipfile.ZipFile(opp_path, "r") as zf:
        xml_bytes: Optional[bytes] = None
        ston_bytes: Optional[bytes] = None

        for name in zf.namelist():
            if name.endswith("model.xml") or name.endswith("model.xmi"):
                xml_bytes = zf.read(name)
            elif name.endswith(".ston") and "diagrams/" in name:
                ston_bytes = zf.read(name)

        if not xml_bytes:
            raise ValueError(f"No model.xml found inside {opp_path}")

        model = parse_xmi(xml_bytes)

        if ston_bytes:
            apply_ston_to_model(ston_bytes, model)

        return model


def _read_template_metadata(
    template_opp_path: str,
) -> Tuple[Optional[str], Optional[str], str, Dict[str, Any], Dict[str, bytes]]:
    """Extract project UUID, pluginVersion, diagram filename, project.json, and extra files."""
    project_id: Optional[str] = None
    plugin_version = "0.0.0+unknown"
    diagram_filename: Optional[str] = None
    project_meta: Dict[str, Any] = {}
    extra_entries: Dict[str, bytes] = {}

    with zipfile.ZipFile(template_opp_path, "r") as tz:
        for entry in tz.namelist():
            if entry.endswith("/"):
                continue
            data = tz.read(entry)
            if entry == "project/project.json":
                try:
                    project_meta = json.loads(data.decode("utf-8"))
                    project_id = project_meta.get("project", {}).get("uuid")
                except Exception:
                    pass
            elif entry == "project/models.json":
                try:
                    models_list = json.loads(data.decode("utf-8"))
                    if isinstance(models_list, list) and models_list:
                        plugin_version = models_list[0].get("pluginVersion", plugin_version)
                except Exception:
                    pass
            elif entry.endswith(".ston") and "/diagrams/" in entry:
                diagram_filename = os.path.basename(entry)
            elif entry not in (
                "project/export-info.json",
            ) and "/model/" not in entry and "/diagrams/" not in entry and not entry.endswith("/export-info.json"):
                extra_entries[entry] = data

    return project_id, plugin_version, diagram_filename or "", project_meta, extra_entries


def save_opp(
    model: OntoUMLModel,
    output_path: str,
    template_opp_path: Optional[str] = None,
    use_pharo_native: bool = False,
) -> None:
    """Save an OntoUMLModel into an OpenPonk `.opp` zip file."""
    model_id = model.id or str(uuid.uuid4())
    model_name = model.name or "Model"
    project_id = str(uuid.uuid4())
    plugin_version = "0.0.0+unknown"
    diagram_filename = f"1-{model_name}.ston"
    extra_entries: Dict[str, bytes] = {}
    exporter_name = "OpenPonk"

    if template_opp_path and os.path.isfile(template_opp_path):
        tpl_pid, tpl_pver, tpl_diag, tpl_meta, extra_entries = _read_template_metadata(template_opp_path)
        if tpl_pid:
            project_id = tpl_pid
        if tpl_pver:
            plugin_version = tpl_pver
        if tpl_diag:
            diagram_filename = tpl_diag
        exporter_name = tpl_meta.get("export", {}).get("exporter", exporter_name)

    xml_str = build_xmi(model, pretty=False)
    ston_str = build_ston(model, include_associations=True)

    now_iso = datetime.now(timezone.utc).astimezone().isoformat()

    export_info_project = {
        "format": "directory",
        "subject": "project",
        "version": 1,
    }
    models_json = [
        {
            "uuid": model_id,
            "plugin": "OntoUMLPlugin",
            "pluginVersion": plugin_version,
        }
    ]
    project_json = {
        "export": {
            "timestamp": now_iso,
            "exporter": exporter_name,
        },
        "project": {
            "uuid": project_id,
            "name": model_name,
        },
    }
    model_export_info = {
        "format": "directory",
        "subject": "modelWithDiagrams",
        "version": 1,
    }
    diagrams_export_info = {
        "format": "ston",
        "subject": "diagram",
        "version": 2,
    }
    model_inner_export_info = {
        "format": "xmi",
        "subject": "model",
        "version": 1,
    }

    parent_dir = os.path.dirname(os.path.abspath(output_path))
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for extra_name, extra_bytes in extra_entries.items():
            zf.writestr(extra_name, extra_bytes)

        zf.writestr("project/export-info.json", json.dumps(export_info_project, indent=4))
        zf.writestr("project/models.json", json.dumps(models_json, indent=4))
        zf.writestr("project/project.json", json.dumps(project_json, indent=4))

        base_model_path = f"project/models/{model_id}"
        zf.writestr(f"{base_model_path}/export-info.json", json.dumps(model_export_info, indent=4))
        zf.writestr(f"{base_model_path}/model/export-info.json", json.dumps(model_inner_export_info, indent=4))
        zf.writestr(f"{base_model_path}/model/model.xml", xml_str)
        zf.writestr(f"{base_model_path}/diagrams/export-info.json", json.dumps(diagrams_export_info, indent=4))
        zf.writestr(f"{base_model_path}/diagrams/{diagram_filename}", ston_str)

    if use_pharo_native and not model.notes:
        finalize_with_openponk(output_path)


def find_openponk_runtime() -> Optional[Tuple[str, str]]:
    """Locate the OpenPonk Pharo binary and image across Linux, macOS, and Windows.

    Resolution order:
      1. Explicit environment variables OPENPONK_PHARO_BIN and OPENPONK_IMAGE.
      2. OPENPONK_HOME directory.
      3. Standard platform installation paths relative to user home / system dirs.
    """
    env_bin = os.environ.get("OPENPONK_PHARO_BIN")
    env_img = os.environ.get("OPENPONK_IMAGE")
    if env_bin and env_img and os.path.isfile(env_bin) and os.path.isfile(env_img):
        return (env_bin, env_img)

    home = Path.home()
    roots: List[Path] = []

    env_home = os.environ.get("OPENPONK_HOME")
    if env_home:
        roots.append(Path(env_home))

    if sys.platform.startswith("win"):
        local_app = os.environ.get("LOCALAPPDATA")
        prog_files = os.environ.get("PROGRAMFILES")
        if local_app:
            roots.extend([Path(local_app) / "OpenPonk", Path(local_app) / "openponk-class-editor"])
        if prog_files:
            roots.extend([Path(prog_files) / "OpenPonk", Path(prog_files) / "openponk-class-editor"])
        roots.extend([home / "openponk", home / "OpenPonk"])
        bin_rel_paths = ["pharo/Pharo.exe", "pharo/bin/Pharo.exe", "Pharo.exe", "pharo-vm/Pharo.exe"]
    elif sys.platform == "darwin":
        roots.extend([
            home / "Applications" / "OpenPonk.app" / "Contents",
            Path("/Applications/OpenPonk.app/Contents"),
            home / ".local" / "share" / "openponk" / "openponk-class-editor-macos",
            home / ".local" / "share" / "openponk" / "openponk-class-editor",
            home / "openponk",
        ])
        bin_rel_paths = [
            "MacOS/Pharo",
            "Resources/pharo/bin/pharo",
            "pharo/bin/pharo",
            "pharo-vm/Pharo.app/Contents/MacOS/Pharo",
        ]
    else:
        roots.extend([
            home / ".local" / "share" / "openponk" / "openponk-class-editor-linux",
            home / ".local" / "share" / "openponk" / "openponk-class-editor",
            home / "openponk" / "openponk-class-editor-linux",
            home / "openponk",
            Path("/opt/openponk"),
            Path("/usr/local/share/openponk"),
        ])
        bin_rel_paths = ["pharo/bin/pharo", "pharo-vm/pharo", "bin/pharo", "pharo"]

    img_rel_paths = [
        "image/openponk-class-editor.image",
        "image/OpenPonk.image",
        "image/Pharo.image",
        "Resources/openponk-class-editor.image",
        "openponk-class-editor.image",
        "openponk.image",
    ]

    for root in roots:
        if not root.exists():
            continue
        found_bin: Optional[Path] = None
        found_img: Optional[Path] = None

        if env_bin and os.path.isfile(env_bin):
            found_bin = Path(env_bin)
        else:
            for brel in bin_rel_paths:
                cand = root / brel
                if cand.is_file():
                    found_bin = cand
                    break

        if env_img and os.path.isfile(env_img):
            found_img = Path(env_img)
        else:
            for irel in img_rel_paths:
                cand = root / irel
                if cand.is_file():
                    found_img = cand
                    break

        if found_bin and found_img:
            return (str(found_bin), str(found_img))

    which_pharo = shutil.which("pharo")
    if which_pharo and env_img and os.path.isfile(env_img):
        return (which_pharo, env_img)

    return None


def finalize_with_openponk(opp_path: str) -> bool:
    """Use headless Pharo OpenPonk to load XMI, run default layout, and save native STON."""
    runtime = find_openponk_runtime()
    if not runtime:
        return False
    pharo_bin, img_path = runtime

    abs_opp = os.path.abspath(opp_path).replace("'", "''")
    st_script = f"""
| zip xmiEntry xmiStr model project workbench targetFile |
targetFile := '{abs_opp}' asFileReference.
zip := ZipArchive new readFrom: targetFile.
xmiEntry := (zip members detect: [ :m | m fileName endsWith: 'model.xml' ]).
xmiStr := xmiEntry contents.
model := OPUMLXMIReader read: xmiStr.
project := OPProject new name: model name; addModel: model; yourself.
workbench := project open.
workbench showAllElementsInAllDiagrams.
workbench focusedEditor diagramController layouter defaultLayout.
workbench projectController saveProjectTo: targetFile.
workbench close.
"""
    env = os.environ.copy()
    env["OPENPONK_LIVESYNC_AUTOSTART"] = "0"

    try:
        res = subprocess.run(
            [pharo_bin, "--headless", img_path, "eval", st_script],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
        return res.returncode == 0
    except Exception:
        return False


def opp_to_dsl(
    opp_path: str,
    include_bounds: bool = False,
    include_layout: Optional[bool] = None,
    include_issues: bool = False,
    **kwargs: Any,
) -> str:
    """Convert an OpenPonk `.opp` archive directly to OUML DSL text."""
    if include_layout is not None:
        include_bounds = include_layout
    model = load_opp(opp_path)
    dsl_text = format_dsl(model, include_bounds=include_bounds)
    if include_issues:
        from .antipatterns import check_model

        issues = check_model(model)
        if issues:
            comment_lines = ["// --- Detected OntoUML Anti-patterns / Issues ---"]
            for issue in issues:
                comment_lines.append(f"// [{issue.severity}] {issue.code}: {issue.message}")
            dsl_text = "\n".join(comment_lines) + "\n\n" + dsl_text
    return dsl_text


def dsl_to_opp(
    dsl_text: str,
    output_path: str,
    template_opp_path: Optional[str] = None,
    use_pharo_native: bool = False,
) -> OntoUMLModel:
    """Compile OUML DSL text into an OpenPonk `.opp` archive."""
    model = parse_dsl(dsl_text)
    save_opp(model, output_path, template_opp_path=template_opp_path, use_pharo_native=use_pharo_native)
    return model


# Compatibility aliases
opp_to_code = opp_to_dsl
code_to_opp = dsl_to_opp


class ProjectConverter:
    """Compatibility wrapper for load_opp / save_opp."""

    @staticmethod
    def opp_to_model(path: str) -> Tuple[OntoUMLModel, Dict[str, Any]]:
        m = load_opp(path)
        return m, {}

    @staticmethod
    def model_to_opp(
        model: OntoUMLModel,
        output_path: str,
        template_opp_path: Optional[str] = None,
    ) -> None:
        save_opp(model, output_path, template_opp_path=template_opp_path)
