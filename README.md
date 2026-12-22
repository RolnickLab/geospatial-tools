# Geospatial-tools

This repository is a collection of tools and scripts for geospatial use cases.

## 🐍 Python Version

This project uses **Python 3.14** and supports Python 3.13 to 3.15 and relies on a `Makefile` for standardized, reproducible commands.

You can read more about the makefile [here](.make/README.md).

## 📦 Package & Environment Management

- **Environment & Dependency Management:** **[uv](https://docs.astral.sh/uv/)** is the **recommended default** tool for fast, reliable dependency installation and virtual environment creation. It can be configured to use **[Poetry](https://python-poetry.org/docs/)** or `conda` via `Makefile.variables`.
- **Configuration:** Review the project-level configurations in [Makefile.variables](Makefile.variables) or set individual preferences in `Makefile.private`.

## ⚡ Quick Start

You can review your current active configurations using this command:

```bash
make info
```

You can list the available targets using this command:

```bash
make targets
```

### 🛠️ Tool-Specific Setup

Select your preferred development stack below. Ensure your `Makefile.variables` are configured to match your choice.

### Install System Tools

If needed, run the command corresponding to your chosen stack to install the necessary system tools.

<details open>
<summary><strong>Stack: uv (Default)</strong></summary>
```bash
make uv-install
```
</details>

### 📦 Installing the Project

Once your tools are configured and installed, run the universal install command. This will create the environment and install all dependencies defined in pyproject.toml.

```bash
make install
```

### 🔌 Activating the Environment

```bash
# Works for uv, poetry, and conda configurations
eval $(make uv-activate)
```

Alternatively, you can use `uv run <command>` directly:

```bash
uv run python <python_script.py>
# or
uv run pre-commit
```

## 🔑 Configuration

### Copernicus Data Space Ecosystem

To access the Copernicus Data Space Ecosystem (CDSE) for searching and downloading Sentinel data, you need to set up your credentials.

1. **Register**: Create an account at [https://documentation.dataspace.copernicus.eu/Registration.html](https://documentation.dataspace.copernicus.eu/Registration.html).

2. **Register** an S3 access key at [https://documentation.dataspace.copernicus.eu/APIs/S3.html](https://documentation.dataspace.copernicus.eu/APIs/S3.html)

3. **Environment Variables**: Set the following environment variables in a `.env` file, or add them to your shell :

    ```bash
    export COPERNICUS_USERNAME="your_username"
    export COPERNICUS_PASSWORD="your_password"
    export AWS_ACCESS_KEY_ID="access_key"
    export AWS_SECRET_ACCESS_KEY="secret_key"
    export COPERNICUS_S3_ENDPOINT="https://eodata.dataspace.copernicus.eu"
    ```

    If these variables are not set, the tools will prompt you for your credentials interactively.

    You can use the [.env.example](.env.example) file as a baseline to create your own `.env` file.

### USGS Landsat (M2M API)

Searching the USGS Landsat STAC catalog is anonymous. Downloading needs the Machine-to-Machine (M2M) API.

1. **Register**: Create an EROS Registration System (ERS) account at [https://ers.cr.usgs.gov/](https://ers.cr.usgs.gov/).

2. **Request M2M access**: On your ERS profile, use "Request Access" and ask for the M2M API with download access.
    Review takes 24 to 48 business hours. Without it, M2M login works but downloads fail with HTTP 403.

3. **Create an application token**: On the ERS profile page, under "Application Tokens", click "Create Application
    Token". Set a "Token Name", an optional "Token Expiration", and allow only the "M2M API" scope. Copy the token right
    away: it is hidden after 60 seconds and cannot be shown again. Each account can hold up to 10 tokens, revocable from
    the profile page. Details: [M2M Application Token Documentation](https://www.usgs.gov/media/files/m2m-application-token-documentation).

4. **Environment Variables**:

    ```bash
    export USGS_USERNAME="your_ers_username"
    export USGS_TOKEN="your_application_token"
    ```

## 📖 Project Usage

## 🌐 Environment & Portability Note

This template is designed for reproducibility using the `lock` files (`uv.lock`).

## 🛠️ Development Workflow

### Adding Dependencies

To add new dependencies, see the [Contributing guidelines](CONTRIBUTING.md#adding-dependencies).

### Pre-commit

This project uses `pre-commit` for automated code formatting and linting. The hooks are defined in `.pre-commit-config.yaml`.

- **Installation:** The `pre-commit install` command installs git hook that run automatically before each commit. It is run automatically when you run the `make install` command. It can also be installed manually with the `make install-precommit` command.
- **Automatic Fixes:** When you `git commit`, `pre-commit` will run. It will automatically fix many formatting issues (like `ruff format`). If it makes changes, your commit will be aborted. Simply `git add .` the changes and commit again.
- **Manual Run:** You can run all checks on all files manually at any time:
    ```bash
    make precommit
    ```
- **Uninstalling:** To remove the git hooks:
    ```bash
    make uninstall-precommit
    ```

**Note about `markdown-link-check`**:

This pre-commit uses a tool called [markdown-link-check](https://github.com/tcort/markdown-link-check). It's a great tool to make sure all your links are up and accessible. Il you need to modify the exception list, say, because you are linking to a private repository and the check keeps failing, add it to the ignore patterns [here](.markdown-link-check.json)

## Other useful development targets

To run linting checks with `ruff`, `flynt` and `docformatter`:

```bash
make check-lint
```

To fix linting with `ruff`, `flynt` and `docformatter`:

```bash
make fix-lint
```

To check types with `ty`:

```bash
make ty
```

To run tests:

```bash
make test
```

To run the notebooks in `tests/test_notebooks/` and compare their outputs (slow: they search live STAC catalogs and
download assets):

```bash
make test-notebooks
```

The Copernicus notebook needs `COPERNICUS_USERNAME` and `COPERNICUS_PASSWORD` in `.env` (see
[Copernicus Data Space Ecosystem](#copernicus-data-space-ecosystem)); without them its download cells fail.

### Nox

Behind the scenes, the targets in this section make use of the
[Nox automation tool](https://nox.thea.codes/en/stable/).

The configurations can be found in the [noxfile.py](noxfile.py) file.

For more information about how `nox` is used in this project, see

### AI Agents

Agent skills, instructions and the planning workflow are described in
[docs/agents/README.md](docs/agents/README.md).

### Contributing

Please read and follow the [Contributing guidelines](CONTRIBUTING.md) for details on submitting code, running tests, and managing dependencies.
