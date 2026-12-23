import assert from "node:assert/strict"
import { mkdtemp, mkdir, rm, utimes, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import plugin from "../src/sci/templates/plugins/sci-memory.js"

const directory = await mkdtemp(join(tmpdir(), "sci-hook-"))
try {
  for (const dir of [".research", "src/physics", "notebooks", "jobs", "data"]) {
    await mkdir(join(directory, dir), {recursive: true})
  }
  let callback
  const dispose = await plugin.setup({
    location: {project: {directory}},
    session: {hook: (name, fn) => {
      assert.equal(name, "context")
      callback = fn
      return {dispose: () => { callback = null }}
    }},
  })
  const status = join(directory, ".research/status.md")
  await writeFile(status, "Initial state")
  await utimes(status, 1, 1)
  await writeFile(join(directory, "data/ignore.py"), "")
  const event = {system: []}
  await callback(event)
  assert.equal(event.system.length, 0)
  await writeFile(join(directory, "src/physics/model.py"), "")
  await callback(event)
  assert.match(event.system[0].text, /sci-memory/)
  await writeFile(status, "Model added")
  await callback(event)
  assert.equal(event.system.length, 1)
  await writeFile(join(directory, "jobs/model_plan.yaml"), "")
  await utimes(join(directory, "jobs/model_plan.yaml"), Date.now()/1000+2, Date.now()/1000+2)
  await callback(event)
  assert.equal(event.system.length, 2)
  await dispose()
  assert.equal(callback, null)
} finally {
  await rm(directory, {recursive: true})
}
