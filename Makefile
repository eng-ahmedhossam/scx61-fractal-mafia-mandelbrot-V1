# Thin wrapper around run.sh (make is optional; "bash run.sh <target>" does the same).
.PHONY: up down check versions serial static cyclic dynamic run test bench image clean

up down check versions serial static cyclic dynamic run test bench image clean:
	bash run.sh $@
