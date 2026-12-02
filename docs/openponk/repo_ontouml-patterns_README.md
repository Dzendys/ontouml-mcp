<!-- Source: https://raw.githubusercontent.com/OpenPonk/ontouml-patterns/main/README.md -->

# OpenPonk: OntoUML Patterns

[![Nightly](https://github.com/OpenPonk/ontouml-patterns/actions/workflows/nightly.yml/badge.svg)](https://github.com/OpenPonk/ontouml-patterns/actions/workflows/nightly.yml) [![Coverage Status](https://coveralls.io/repos/github/OpenPonk/ontouml-patterns/badge.svg?branch=master)](https://coveralls.io/github/OpenPonk/ontouml-patterns?branch=master)

Ontology-driven design patterns catalog and instantiation wizards for OntoUML diagrams, extending [`class-editor`](https://github.com/OpenPonk/class-editor) and [`ontouml-profile`](https://github.com/OpenPonk/ontouml-profile). Included automatically in `class-editor` (`complete`) and all-in-one builds.

## Installation

See [openponk.org/#direct-installation](https://openponk.org/#direct-installation) for the supported Pharo version.

```smalltalk
Metacello new
	baseline: 'OpenPonkOntoUMLPatterns';
	repository: 'github://OpenPonk/ontouml-patterns';
	load.
```

## Documentation

Part of the [OpenPonk](https://openponk.org) platform. For architecture, the repository catalog, and contributing guidelines, see [`OpenPonk/.github`](https://github.com/OpenPonk/.github/blob/main/profile/README.md).
