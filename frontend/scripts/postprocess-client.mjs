import { readFileSync, writeFileSync } from "node:fs"
import { resolve } from "node:path"

const sdkPath = resolve(process.cwd(), "src/client/sdk.gen.ts")
const original = readFileSync(sdkPath, "utf8")

const patched = original

if (patched !== original) {
  writeFileSync(sdkPath, patched, "utf8")
}
