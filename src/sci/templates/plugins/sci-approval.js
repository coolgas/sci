import { createHash, randomBytes } from "node:crypto"
import { readFile, realpath, rename, stat, unlink, writeFile } from "node:fs/promises"
import { join } from "node:path"
import { isDeepStrictEqual } from "node:util"

// Authority lives only inside this plugin instance. Project files, model text
// and old approval messages are never read as permission to execute jobs.
const topicName = /^[a-z][a-z0-9_]*(?:\/[a-z][a-z0-9_]*)*$/
const preparation = /^sci (?:check|plan [a-z][a-z0-9_/]*|sync notebooks\/[a-z][a-z0-9_/]*\.ipynb)$/
const planning = new Set([
  "read", "glob", "grep", "edit", "external_directory", "skill", "question",
  "webfetch", "websearch", "sci_review_plan",
])
const remote = /\b(?:ssh(?:pass)?|sftp|scp|rsync|sbatch|srun|salloc|qsub|bsub|kubectl|curl|wget|mosh|paramiko|fabric)\b/i
const locked = "Jobs are locked. Finish the plan, call sci_review_plan and wait for the human's approval reply."
const reviewID = "sci-approval"
const reviewLine = /^> \*\*Plan review \(local(?:\+remote)?\)\*\* · Reply in (?:OpenCode|Codex): `Approve [a-f0-9]{8}` · Valid only for this review\.$/
const sha256 = data => createHash("sha256").update(data).digest("hex")

// sci sync emits a fixed YAML header, one JSON flow value per field and a
// literal Markdown block. Read only that generated subset; never execute YAML.
async function inspectMirror(root, topic, book, text) {
  const mirror = `jobs/${topic}_plan.yaml`
  const file = join(root, mirror)
  if (await realpath(file) !== file) throw new Error("Expected a local YAML mirror.")
  const before = await stat(file, {bigint:true})
  if (!before.isFile()) throw new Error("Expected a regular YAML mirror.")
  const bytes = await readFile(file)
  const after = await stat(file, {bigint:true})
  const info = book.metadata.sci
  const digest = sha256(bytes)
  const textHash = sha256(text)
  const lines = bytes.toString("utf8").split("\n")
  const start = lines.indexOf("spec:")
  const end = lines.indexOf("markdown: |2-")
  const tables = book.cells.filter(cell => cell.id === "sci-spec")
  const table = tables[0]?.source
  if (before.ino !== after.ino || before.ctimeNs !== after.ctimeNs ||
      digest !== info.mirror_sha256 || start < 0 || end <= start ||
      !lines.includes(`notebook: ${join("notebooks", topic + "_plan.ipynb")}`) ||
      !lines.includes(`text_sha256: ${textHash}`) || !lines.includes("kind: plan") ||
      lines.slice(end + 1, -1).map(line => line.slice(2)).join("\n") !== text.trimEnd() ||
      tables.length !== 1 || sha256(Array.isArray(table) ? table.join("") : table) !== info.table_sha256) {
    throw new Error(`Missing or stale ${mirror}. Reconcile the pair and run sci sync before review.`)
  }
  const fields = Object.fromEntries(lines.slice(start + 1, end).map(line => {
    const match = /^  ([a-z]+): (.+)$/.exec(line)
    if (!match || /TODO/i.test(line)) throw new Error(`Unfinished specification: ${mirror}`)
    return [match[1], JSON.parse(match[2])]
  }))
  if (!isDeepStrictEqual(fields, info.spec) || !fields.execution?.scope ||
      !["objective","model","method","parameters","observables","constraints","validation","deliverables"]
        .every(name => Object.hasOwn(fields, name))) {
    throw new Error(`Notebook specification disagrees with ${mirror}. Run sci sync.`)
  }
  return {mirror, execution:fields.execution, mirrorDigest:digest,
    mirrorVersion:`${after.ino}:${after.ctimeNs}`, revision:sha256(`${textHash}:${digest}`)}
}

async function inspect(root, topic, editing = false) {
  if (!topicName.test(topic)) throw new Error("Use a topic such as kagome/ancilla.")
  const path = `notebooks/${topic}_plan.ipynb`
  const file = join(root, path)
  if (await realpath(file) !== file) throw new Error("The plan must be a local notebook.")
  const before = await stat(file, { bigint: true })
  if (!before.isFile()) throw new Error("Expected a plan notebook.")
  const bytes = await readFile(file)
  const after = await stat(file, { bigint: true })
  if (before.ino !== after.ino || before.ctimeNs !== after.ctimeNs) throw new Error("Plan changed during review.")
  const book = JSON.parse(bytes.toString("utf8"))
  if (book.nbformat !== 4 || book.metadata?.sci?.kind !== "plan" ||
      book.metadata.sci.topic !== topic || !Array.isArray(book.cells)) {
    throw new Error("Check the notebook's plan metadata.")
  }
  const notices = book.cells.filter(cell => cell.id === reviewID)
  if (notices.length > 1) throw new Error("Duplicate review cells. Check the plan before continuing.")
  const text = book.cells.map(cell => {
    if (cell.cell_type !== "markdown" || Object.keys(cell.attachments ?? {}).length) {
      throw new Error("Use Markdown cells and keep the execution scope in the plan.")
    }
    const source = Array.isArray(cell.source) ? cell.source.join("") : cell.source
    if (cell.id === reviewID) {
      if (!reviewLine.test(source)) throw new Error("Review cell was edited. Preserve any notes in a separate cell.")
      return null
    }
    return source.trim()
  }).filter(source => source !== null).join("\n\n").trim() + "\n"
  const narrative = book.cells.filter(c => ![reviewID, "sci-spec"].includes(c.id))
    .map(c => Array.isArray(c.source) ? c.source.join("") : c.source).join("\n")
  if (/TODO:/i.test(text) || !narrative.replace(/^#+.*$/gm, "").trim()) {
    throw new Error("Complete the draft before requesting approval.")
  }
  return {
    path, digest: sha256(bytes), ...await inspectMirror(root, topic, book, text),
    version: `${after.ino}:${after.ctimeNs}`,
    ...(editing ? { book, mode: Number(after.mode & 0o777n) } : {}),
  }
}

async function publishCode(root, topic, original, target, code) {
  const { book, path, mode } = original
  book.cells = book.cells.filter(cell => cell.id !== reviewID)
  book.cells.splice(1, 0, {
    id: reviewID, cell_type: "markdown", metadata: {},
    source: `> **Plan review (${target})** · Reply in OpenCode: \`Approve ${code}\` · Valid only for this review.`,
  })
  const file = join(root, path)
  const temp = `${file}.${randomBytes(12).toString("hex")}.tmp`
  const contents = JSON.stringify(book, null, 1) + "\n"
  try {
    await writeFile(temp, contents, {flag: "wx", mode})
    const latest = await inspect(root, topic)
    if (latest.version !== original.version || latest.digest !== original.digest ||
        latest.mirrorVersion !== original.mirrorVersion || latest.revision !== original.revision) {
      throw new Error("Plan changed during review. Read the latest notebook and YAML and retry.")
    }
    await rename(temp, file)
  } finally {
    await unlink(temp).catch(error => { if (error.code !== "ENOENT") throw error })
  }
  // The grant must cover the exact notebook the human will see, including the code.
  const saved = await inspect(root, topic)
  if (saved.digest !== sha256(contents) || saved.revision !== original.revision ||
      saved.mirrorVersion !== original.mirrorVersion) {
    throw new Error("Plan changed while saving the code. Request a new review.")
  }
  return saved
}

export default {
  id: "sci-approval",
  async setup(ctx) {
    const root = await realpath(ctx.location.project.directory)
    const sessions = new Map()
    const registrations = []

    async function current(sessionID) {
      const request = sessions.get(sessionID)
      if (!request) return
      try {
        const plan = await inspect(root, request.topic)
        if (plan.digest === request.digest && plan.version === request.version &&
            plan.mirrorDigest === request.mirrorDigest && plan.mirrorVersion === request.mirrorVersion &&
            sessions.get(sessionID) === request) return request
      } catch {
        // Missing, unreadable or invalid plans always lock the session.
      }
      if (sessions.get(sessionID) === request) sessions.delete(sessionID)
    }

    registrations.push(await ctx.permission.hook("evaluate", async event => {
      const { action, resources, sessionID } = event
      if (action === "shell" && resources.some(cmd => /\bsci\s+upgrade\b/.test(cmd))) {
        event.effect = "deny"
        event.message = "Workspace upgrades are a human choice. Use sci upgrade in an external terminal."
        return
      }
      if (action === "edit" && resources.some(p => /(?:^|\/)\.opencode\/plugins(?:\/|$)/.test(p))) {
        event.effect = "deny"
        event.message = "Research agents cannot change project plugins."
        return
      }
      if (planning.has(action)) {
        if (action === "edit" && resources.some(p => /_plan\.(?:ipynb|yaml)$/.test(p))) sessions.delete(sessionID)
        return
      }
      if (action === "shell" && resources.length && resources.every(cmd => preparation.test(cmd))) {
        if (resources.some(cmd => cmd.startsWith("sci plan ") || cmd.endsWith("_plan.ipynb"))) sessions.delete(sessionID)
        return
      }
      const review = await current(sessionID)
      if (!review?.approved || sessions.get(sessionID) !== review) {
        event.effect = "deny"
        event.message = locked
      } else if (action === "shell" && resources.some(cmd => /^sci align /.test(cmd) &&
                 cmd.split(/\s+/)[2] !== review.topic)) {
        event.effect = "deny"
        event.message = "This session has approval for a different plan."
      } else if (review.target === "local" && (action !== "shell" || resources.some(cmd => remote.test(cmd)))) {
        event.effect = "deny"
        event.message = "Only local computation was approved. Request a new review for remote work."
      }
      // Never promote an existing ask or deny to allow.
    }))

    registrations.push(await ctx.tool.transform(editor => editor.add({
      name: "sci_review_plan",
      description: "Review a synced plan notebook and jobs/ YAML together. Copy target and scope exactly from spec.execution. Show the review code and wait.",
      options: { codemode: false },
      input: {
        type: "object",
        properties: {
          topic: { type: "string", description: "Plan topic, e.g. kagome/ancilla" },
          target: { type: "string", enum: ["local", "local+remote"] },
          scope: { type: "string", description: "Specific jobs, parameters, destination, resource limits and exclusions shown to the human." },
        },
        required: ["topic", "target", "scope"], additionalProperties: false,
      },
      async execute({ topic, target, scope }, { sessionID, agent, messageID, id }) {
        sessions.delete(sessionID)
        if (!sessionID || !scope.trim() || !["local", "local+remote"].includes(target)) {
          throw new Error("Specify the destination and bounded scope of work.")
        }
        const original = await inspect(root, topic, true)
        if (target !== original.execution.target || scope !== original.execution.scope) {
          throw new Error("Requested target and scope must match the notebook and YAML execution specification exactly.")
        }
        await ctx.permission.assert({
          sessionID, agent, source: {type: "tool", messageID, id},
          action: "edit", resources: [original.path],
        })
        const code = randomBytes(4).toString("hex")
        const plan = await publishCode(root, topic, original, target, code)
        sessions.set(sessionID, { ...plan, topic, scope, target, code, approved: false })
        return { content: `Review ${plan.path} and ${plan.mirror} (revision ${plan.revision.slice(0, 12)}). Code saved under the title.\n` +
          `Proposed ${target} work: ${scope}\n` +
          `Link the notebook and show this scope. End the turn. Only the human can reply "Approve ${code}" ` +
          "to confirm this notebook and authorize these jobs. Otherwise discuss revisions." }
      },
    })))

    registrations.push(await ctx.session.hook("prompt", async ({ sessionID, prompt }) => {
      const text = prompt.text?.trim() ?? ""
      if (/^(?:pause|stop|revoke) jobs[.!]?$/i.test(text)) {
        sessions.delete(sessionID)
        return
      }
      const match = /^approve ([a-f0-9]{8})$/i.exec(text)
      if (!match) return
      const request = await current(sessionID)
      if (request && !request.approved && request.code === match[1].toLowerCase()) {
        request.approved = true
      }
    }))

    registrations.push(await ctx.session.hook("context", async event => {
      const review = await current(event.sessionID)
      const state = review?.approved
        ? `Human approved ${review.path} and ${review.mirror} (${review.revision.slice(0, 12)}), ${review.target} only. ` +
          "Read inputs from the reviewed YAML. Record the exact scope once via sci align before computation."
        : review ? "Awaiting human review. No local or remote jobs. End the turn after showing the request." : locked
      event.system.push({ type: "text", text: state })
    }))

    return async () => {
      sessions.clear()
      for (const registration of registrations) await registration.dispose()
    }
  },
}
