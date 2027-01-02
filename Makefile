.PHONY: dev db check e2e evals learn

dev db check e2e evals learn:
	node scripts/task.mjs $@
