.PHONY: dev db check learn

dev db check learn:
	node scripts/task.mjs $@
