// Exercise the OpenCode hooks with simulated permission events. No jobs are run.
import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import plugin from "../src/sci/templates/plugins/sci-approval.js"

const directory = await mkdtemp(join(tmpdir(), "sci-gate-"))
const hooks = {}
let tool, onEdit
const register = (name, fn) => {
  hooks[name] = fn
  return { dispose: () => delete hooks[name] }
}
const dispose = await plugin.setup({
  location: {project: {directory}},
  session: {hook: register},
  permission: {hook: register, async assert(event) {
    assert.equal(event.action, "edit")
    assert.deepEqual(event.resources, ["notebooks/physics/test_plan.ipynb"])
    await onEdit?.()
  }},
  tool: {transform(fn) {
    fn({add(value) { tool = value }})
    return {dispose() { tool = null }}
  }},
})
const sessionID = "ses_test"
const topic = "physics/test"
const path = join(directory, "notebooks/physics/test_plan.ipynb")
const mirror = join(directory, "jobs/physics/test_plan.yaml")
const python = fileURLToPath(new URL(process.platform === "win32"
  ? "../.venv/Scripts/python.exe" : "../.venv/bin/python", import.meta.url))
const job = "python simulate.py"
const remote = "ssh cluster sbatch batch.sh"
async function save(source, target="local") {
  await rm(mirror, {force:true})
  await writeFile(path, JSON.stringify({
    nbformat: 4, nbformat_minor: 5, metadata: {sci: {kind: "plan", topic, spec: {
      objective:"Check limits", model:{lattice:"square"}, method:{solver:"ED"},
      parameters:{L:[2,4],tolerance:1e-10}, observables:{q:"overlap"},
      constraints:["Exact only"],validation:{residual:"below tolerance"},
      deliverables:{scan:"figure"}, execution:{target,scope:"One small benchmark"},
    }}},
    cells: [{id: "a", cell_type: "markdown", metadata: {}, source}],
  }))
  execFileSync(python, ["-c", `
from pathlib import Path
from sci.notebooks import sync
sync(Path.cwd(), Path("notebooks/physics/test_plan.ipynb"))
`], {cwd:directory})
}
async function evaluate(command, id=sessionID, action="shell", effect="allow") {
  const event = {sessionID:id, action, resources:[command], effect}
  await hooks.evaluate(event)
  return event.effect
}
async function review(target="local") {
  const result = await tool.execute({topic, target, scope: "One small benchmark"}, {sessionID})
  const reply = result.content.match(/Approve [a-f0-9]{8}/)[0]
  const {cells} = JSON.parse(await readFile(path, "utf8"))
  assert.equal(cells.filter(c => c.id === "sci-approval").length, 1)
  assert.equal(cells[1].cell_type, "markdown")
  assert.ok(cells[1].source.includes(`\`${reply}\``))
  assert.ok(cells[1].source.includes(`(${target})`))
  return reply
}
const prompt = (text, id=sessionID) => hooks.prompt({sessionID:id, prompt:{text}})
try {
  assert.equal(tool.name, "sci_review_plan")
  await mkdir(join(directory, "notebooks/physics"), {recursive:true})
  await mkdir(join(directory, "src/physics/test"), {recursive:true})
  await mkdir(join(directory, ".research/physics/test"), {recursive:true})
  await writeFile(join(directory, ".research/physics/test/history.md"), "Previously approved")
  for (const cmd of [job, remote, "sbatch a.sh", "pytest", "uv run python -m nbclient",
    "sci align physics/test --scope pilot", "sci check && python job.py"]) {
    assert.equal(await evaluate(cmd), "deny")
  }
  assert.equal(await evaluate("sci plan physics/test"), "allow")
  assert.equal(await evaluate("sci sync notebooks/physics/test_plan.ipynb"), "allow")
  assert.equal(await evaluate("sci check"), "allow")
  assert.equal(await evaluate(path, sessionID, "edit"), "allow")
  assert.equal(await evaluate(".opencode/plugins/sci-approval.js",sessionID,"edit"), "deny")
  assert.equal(await evaluate("*", sessionID, "execute"), "deny")
  assert.equal(await evaluate("*", sessionID, "mcp_submit"), "deny")
  await assert.rejects(review())
  await save("# Question\nTODO: test")
  await assert.rejects(review())
  await save("# Question\nCheck the limit.")
  await assert.rejects(review("local+remote"), /scope must match/)
  await assert.rejects(tool.execute({topic, target:"local", scope:"Production"}, {sessionID}), /scope must match/)
  onEdit = () => { throw new Error("Edit denied") }
  await assert.rejects(review(), /Edit denied/)
  assert.equal(JSON.parse(await readFile(path, "utf8")).cells.length, 2)
  onEdit = () => save("Concurrent human edit")
  await assert.rejects(review(), /changed during review/)
  assert.equal(JSON.parse(await readFile(path, "utf8")).cells[0].source.join(""), "Concurrent human edit")
  onEdit = undefined
  await save("# Question\nCheck the limit.")
  const pending = await review()
  await writeFile(mirror, "changed while awaiting approval")
  await prompt(pending)
  assert.equal(await evaluate(job), "deny")
  await assert.rejects(review(), /stale/)
  await save("# Question\nCheck the limit.")
  await prompt(await review())
  assert.equal(await evaluate(job), "allow")
  await rm(mirror)
  assert.equal(await evaluate(job), "deny")
  await save("# Question\nCheck the limit.")
  const previous = await review()
  // OpenCode can replace a Codex notice, but requires its own fresh approval.
  const codex = JSON.parse(await readFile(path, "utf8"))
  codex.cells[1].source = codex.cells[1].source.replace("Reply in OpenCode", "Reply in Codex")
  await writeFile(path, JSON.stringify(codex))
  await prompt(previous)
  assert.equal(await evaluate(job), "deny")
  const first = await review()
  assert.match(await readFile(path, "utf8"), /Reply in OpenCode/)
  await prompt("go")
  await prompt("Do not " + first)
  await prompt(first, "ses_other")
  assert.equal(await evaluate(job), "deny")
  const second = await review()
  assert.equal((await readFile(path, "utf8")).includes(first), false)
  await prompt(first)
  assert.equal(await evaluate(job), "deny")
  await prompt(second)
  assert.equal(await evaluate(job), "allow")
  assert.equal(await evaluate(job, sessionID, "shell", "ask"), "ask")
  assert.equal(await evaluate(job, "ses_other"), "deny")
  assert.equal(await evaluate(remote), "deny")
  assert.equal(await evaluate("sci align other --scope pilot"), "deny")
  const event = {sessionID,system:[]}
  await hooks.context(event)
  assert.match(event.system[0].text, /Human approved/)
  const edited = JSON.parse(await readFile(path, "utf8"))
  edited.cells[1].source += " Human notes"
  await writeFile(path, JSON.stringify(edited))
  assert.equal(await evaluate(job), "deny")
  await assert.rejects(review(), /Review cell was edited/)
  await save("# Question\nCheck the limit.")
  await prompt(await review())
  await save("Modified after approval")
  assert.equal(await evaluate(job), "deny")
  await prompt(second)
  assert.equal(await evaluate(job), "deny")
  await save("New scope", "local+remote")
  const late = await review("local+remote")
  await save("Modified while the user was reading", "local+remote")
  await prompt(late)
  assert.equal(await evaluate(remote), "deny")
  const approved = await review("local+remote")
  await prompt(approved)
  assert.equal(await evaluate(remote), "allow")
  assert.equal(await evaluate("sci upgrade --apply"), "deny")
  await prompt("Pause jobs")
  await prompt(approved)
  assert.equal(await evaluate(remote), "deny")
  await prompt(await review("local+remote"))
  await evaluate("sci plan physics/second")
  assert.equal(await evaluate(job), "deny")
  await save("Local again")
  await prompt(await review())
  await rm(path)
  assert.equal(await evaluate(job), "deny")
} finally {
  await dispose()
  await rm(directory, {recursive:true})
}
