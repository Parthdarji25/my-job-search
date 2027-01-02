// How to call Docker here. On Windows it may exist only inside WSL.
import { spawnSync } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const here = spawnSync("docker", ["--version"], { stdio: "ignore" }).status === 0;
// --exec starts Docker without a Linux shell in between, so that no argument is changed on the way.
export const docker = here ? ["docker"] : ["wsl", "-d", "Ubuntu", "--cd", root, "--exec", "docker"];
