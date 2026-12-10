.PHONY: build-FoundationFunction

build-FoundationFunction:
	python3.12 -m pip install --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --only-binary=:all: -r requirements.txt -t "$(ARTIFACTS_DIR)"
	tar --exclude=__pycache__ -cf - app | tar -xf - -C "$(ARTIFACTS_DIR)"
