<!-- Source: https://raw.githubusercontent.com/OpenPonk/validation/main/README.md -->

# OpenPonk: Validation

[![Nightly](https://github.com/OpenPonk/validation/actions/workflows/nightly.yml/badge.svg)](https://github.com/OpenPonk/validation/actions/workflows/nightly.yml) [![Coverage Status](https://coveralls.io/repos/github/OpenPonk/validation/badge.svg?branch=main)](https://coveralls.io/repos/github/OpenPonk/validation?branch=main)

Model validation framework and Spec2 diagnostic UI with transient diagram highlighting for [OpenPonk](https://openponk.org) models and diagrams.

## Installation

See [openponk.org/#direct-installation](https://openponk.org/#direct-installation) for the supported Pharo version.

```smalltalk
Metacello new
	baseline: 'OpenPonkValidation';
	repository: 'github://OpenPonk/validation:main';
	load.
```

For GUI-independent headless model validation only, load group `'model'` (`load: 'model'`).

## Documentation

Part of the [OpenPonk](https://openponk.org) platform. For architecture, the repository catalog, and contributing guidelines, see [`OpenPonk/.github`](https://github.com/OpenPonk/.github/blob/main/profile/README.md).
