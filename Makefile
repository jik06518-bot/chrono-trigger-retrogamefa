PYTHON ?= python3
JOT ?= $(CURDIR)/build/jetsoftime
JOT_REF := 3af9a5a8fa5db7cd47740c791fa6580f7a4efa44
OUTPUT ?= $(CURDIR)/extracted/snes/chrono-trigger-dialogue-fa.txt

.PHONY: verify-rom bootstrap extract
verify-rom:
	@test -n "$(ROM)" || { echo "Set ROM=/absolute/path/to/rom-or-zip"; exit 1; }
	$(PYTHON) tools/verify_rom.py "$(ROM)"

bootstrap:
	@if [ ! -e "$(JOT)" ]; then git clone https://github.com/Pseudoarc/jetsoftime.git "$(JOT)"; fi
	@git -C "$(JOT)" cat-file -e "$(JOT_REF)^{commit}"
	@git -C "$(JOT)" -c advice.detachedHead=false checkout --detach "$(JOT_REF)"

extract: verify-rom
	@test "$$(git -C "$(JOT)" rev-parse HEAD)" = "$(JOT_REF)"
	@mkdir -p "$$(dirname -- "$(OUTPUT)")"
	@rom="$(ROM)"; output="$(OUTPUT)"; \
	case "$$rom" in /*) ;; *) rom="$$PWD/$$rom";; esac; \
	case "$$output" in /*) ;; *) output="$$PWD/$$output";; esac; \
	cd "$(JOT)/sourcefiles" && PYTHONPATH=. $(PYTHON) "$(CURDIR)/tools/extraction/export_dialogue.py" "$$rom" "$$output"

TRANSLATION ?=
ASAR ?= asar
FA_FONT ?= $(CURDIR)/build/fonts/Vazirmatn-Medium.ttf
DIALOGUE_FONT ?= $(CURDIR)/build/fonts/PersianScreen-Regular.ttf
ARAD_FONT ?= $(CURDIR)/build/fonts/Arad-SemiBold.ttf
ROOYIN_FONT ?= $(CURDIR)/build/fonts/RooyinFree-Bold.ttf
UNIXEL_FONT ?= $(CURDIR)/build/fonts/unixel-Regular.ttf
SAMIM_FONT ?= $(CURDIR)/build/fonts/Samim-Medium.ttf
PROTOTYPE_DIR ?= $(CURDIR)/build/prototype

.PHONY: prototype
prototype:
	@test -n "$(ROM)" && test -n "$(TRANSLATION)" || { echo "Set absolute ROM and TRANSLATION paths"; exit 1; }
	@test "$$(git -C "$(JOT)" rev-parse HEAD)" = "$(JOT_REF)"
	@assembler="$$(command -v "$(ASAR)")" && \
	cd "$(JOT)/sourcefiles" && PYTHONPATH="$(CURDIR):$$PWD:$$PYTHONPATH" \
		$(PYTHON) -m tools.patching.build_prototype --rom "$(ROM)" \
		--translation "$(TRANSLATION)" --asar "$$assembler" --font "$(FA_FONT)" --dialogue-font "$(DIALOGUE_FONT)" --arad "$(ARAD_FONT)" --rooyin "$(ROOYIN_FONT)" \
		--unixel "$(UNIXEL_FONT)" --samim "$(SAMIM_FONT)" --output "$(PROTOTYPE_DIR)"

.PHONY: font-sources
font-sources:
	$(PYTHON) tools/text/fetch_fonts.py

.PHONY: audit-events
audit-events:
	@test -n "$(ROM)" && test -n "$(TRANSLATION)" && test -n "$(PATCHED)" || { echo "Set ROM, TRANSLATION and PATCHED paths"; exit 1; }
	@test "$$(git -C "$(JOT)" rev-parse HEAD)" = "$(JOT_REF)"
	@rom="$$(realpath "$(ROM)")" && source_json="$$(realpath "$(TRANSLATION)")" && patched="$$(realpath "$(PATCHED)")" && \
	cd "$(JOT)/sourcefiles" && PYTHONPATH="$(CURDIR):$$PWD:$$PYTHONPATH" \
		$(PYTHON) -m tools.patching.audit_events --rom "$$rom" --translation "$$source_json" --patched "$$patched"
