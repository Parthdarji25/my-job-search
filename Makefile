.PHONY: dev db check e2e learn

dev db check e2e learn:
	node scripts/task.mjs $@
