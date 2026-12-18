# Project and Private variables and targets import to override variables for local
# This is to make sure, sometimes the Makefile includes don't work.

## -- UV targets ---------------------------------------------------------------------------------------------------- ##
ENV_TOOL := $(shell command -v uv 2> /dev/null)
# Where the standalone installer puts uv and uvx
LOCAL_UV_DIR := $(shell echo $$HOME/.local/bin)
LOCAL_UV_PATH := $(LOCAL_UV_DIR)/uv
ifeq ($(ENV_TOOL),)
	ENV_TOOL := $(LOCAL_UV_PATH)
endif
# Do not rename these unless you also rename across all other make files in .make/
ENV_COMMAND_TOOL := $(ENV_TOOL) run
ENV_INSTALL_TOOL := $(ENV_TOOL) sync -p $(PYTHON_VERSION)

.PHONY: uv-install-auto
uv-install-auto:
	@$(ENV_TOOL) --version; \
	if [ $$? != "0" ]; then \
		make -s _uv-install-standalone; \
	fi;

.PHONY: uv-install
uv-install: ## Install uv interactively, with the standalone installer.
	@echo "Looking for uv version...";\
	$(ENV_TOOL) --version; \
	if [ $$? != "0" ]; then \
		if [ "$(AUTO_INSTALL)" = "true" ]; then \
			ans="y";\
		else \
			echo "uv not found..."; \
			echo ""; \
			echo -n "Would you like to install uv in [$(LOCAL_UV_DIR)] with the standalone installer? [y/N]: "; \
			read ans; \
		fi; \
		case $$ans in \
			[Yy]*) \
				make -s _uv-install-standalone; \
				;; \
			*) \
				echo "Skipping installation."; \
				echo " "; \
				;; \
		esac; \
	fi;

# See https://docs.astral.sh/uv/getting-started/installation/#standalone-installer
.PHONY: _uv-install-standalone
_uv-install-standalone:
	@echo "Installing uv in [$(LOCAL_UV_DIR)]"
	@set -o pipefail; \
	curl -LsSf https://astral.sh/uv/install.sh | UV_INSTALL_DIR=$(LOCAL_UV_DIR) sh

.PHONY: uv-create-env
uv-create-env: ## Create a virtual environment for uv, using the project's python version.
	@$(ENV_TOOL) python install $(PYTHON_VERSION)
	@$(ENV_TOOL) venv --python $(PYTHON_VERSION)

.PHONY: uv-activate
uv-activate: ## Print out the shell command to activate the project's uv environment.
	@make -s venv-activate

.PHONY: uv-remove-env
uv-remove-env: ## Remove current project's uv managed environment.
	@make -s venv-remove

.PHONY: uv-uninstall
uv-uninstall: uv-remove-env ## Uninstall the standalone uv and the created environment
	@if [ "$(AUTO_INSTALL)" = "true" ]; then \
		ans="y";\
	else \
		echo ""; \
		echo -n "Would you like to uninstall the standalone uv from [$(LOCAL_UV_DIR)]? [y/N]: "; \
		read ans; \
	fi; \
	case $$ans in \
		[Yy]*) \
			rm -f $(LOCAL_UV_DIR)/uv $(LOCAL_UV_DIR)/uvx; \
			echo "uv's cache, Python installs and tools are kept: see 'uv cache dir', 'uv python dir' and 'uv tool dir'."; \
			;; \
		*) \
			echo "Skipping uninstallation."; \
			echo " "; \
			;; \
	esac; \

## -- Specific install targets (All install targets will install uv if the tool is not found using) ----------------- ##
.PHONY: _remind-env-activate
_remind-env-activate:
	@echo ""
	@echo "Activate your environment using the following command:"
	@echo ""
	@make -s uv-activate
	@echo ""
	@echo "or use the eval bash command : eval \$$(make uv-activate)"
	@echo ""
	@echo "You can also use the following command line to interact with the environment directly"
	@echo ""
	@echo "  $$ uv run <command>"
	@echo ""

.PHONY: install-dev
install-dev: uv-install-auto ## Install the application along with developer dependencies
	@$(ENV_INSTALL_TOOL) --group dev --all-packages
	@make -s _remind-env-activate

.PHONY: install-all
install-all: uv-install-auto ## Install the application and all it's dependency groups
	@$(ENV_INSTALL_TOOL) --all-extras --all-packages
	@make -s _remind-env-activate

.PHONY: install-jupyterlab
install-jupyterlab: uv-install-auto ## Install Jupyter Lab dependencies
	@$(ENV_INSTALL_TOOL) --extra lab --all-packages
	@make -s _remind-env-activate

.PHONY: install-ml
install-ml: uv-install-auto ## Install the application, developer dependencies and the ML extra
	@$(ENV_INSTALL_TOOL) --group dev --extra ml --all-packages
	@make -s _remind-env-activate

.PHONY: install-docs
install-docs: uv-install-auto ## Install docs related dependencies (properdocs)
	@$(ENV_INSTALL_TOOL) --extra docs --all-packages
	@make -s _remind-env-activate

.PHONY: install-package
install-package: uv-install-auto ## Install the application package only
	@$(ENV_INSTALL_TOOL) --no-dev --all-packages
	@make -s _remind-env-activate
