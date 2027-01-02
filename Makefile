.PHONY: dev db check e2e evals learn image

dev db check e2e evals learn image:
	node scripts/task.mjs $@
