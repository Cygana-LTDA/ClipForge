import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { parseArgs } from 'node:util'

const { values } = parseArgs({ options: { api: { type: 'string' }, mode: { type: 'string', default: 'dry-run' } } })
assert(values.api, 'Pass --api with the URL of a disposable local API instance.')
const api = new URL(values.api)
assert(api.protocol === 'http:' && api.hostname === '127.0.0.1' && api.port && api.port !== '5187'
  && !api.username && !api.password && !api.search && !api.hash && /^\/api\/?$/.test(api.pathname),
'Use a separate loopback port and a disposable Storage:DataRoot for smoke tests.')
assert(['dry-run', 'apply'].includes(values.mode), 'Pass --mode dry-run or --mode apply.')

const projectsRoute = '/production-projects'
const base = `${api.origin}/api`
const fixture = async name => JSON.parse(await readFile(new URL(`../fixtures/${name}.json`, import.meta.url), 'utf8'))
// The version an agent records is the one in the header of the Skill, never a copy of it.
const skill = 'clipforge-narrative-production'
const skillVersion = (await readFile(new URL('../SKILL.md', import.meta.url), 'utf8')).match(/^\s+version:\s*"([^"]+)"/m)[1]
const started = performance.now()
const runId = randomUUID()
let projectId
let creationKey

function state(value) {
  assert.equal(value?.contract, 'clipforge.production-state')
  assert.equal(value.version, 1, 'Incompatible state contract version')
  return value
}

async function call(route, { command, key, status = 200, code, discard = false } = {}) {
  const response = await fetch(base + route, {
    method: command ? 'POST' : 'GET',
    redirect: 'error',
    signal: AbortSignal.timeout(10000),
    ...(command && { headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify(command) }),
  })
  assert.equal(response.status, status, `${route}: ${response.status} ${response.statusText}`)
  if (discard) {
    await response.body.cancel()
    return
  }
  const data = await response.json()
  if (code) assert.equal(data.code, code)
  return data
}

function agent(key) {
  return { requestId: key, agentRunId: runId, skill, skillVersion }
}

function verifyAudit(project, requestId, action) {
  const events = project.audit.filter(event => event.requestId === requestId)
  assert.equal(events.length, 1, `Expected one audit event for ${requestId}`)
  assert.equal(events[0].action, action)
  return events[0]
}

try {
  assert.equal((await call('/health')).status, 'ok')
  const baseline = (await call(projectsRoute)).map(state)
  const incompatibleState = await fixture('state-incompatible')
  assert.throws(() => state(incompatibleState), /Incompatible state contract version/)
  if (values.mode === 'dry-run') {
    console.log(JSON.stringify({ mode: 'dry-run', existingProjects: baseline.length, supportedStateVersion: 1, mutations: 0 }))
  } else {
    const invalid = await fixture('create-incompatible')
    await call(projectsRoute, { command: invalid, key: `${runId}:invalid`, status: 400, code: 'invalid_brief' })
    assert.equal((await call(projectsRoute)).length, baseline.length)

    const created = await fixture('create-compatible')
    created.brief.title += ` [${runId}]`
    creationKey = `${runId}:create`
    const creation = { ...created, actor: agent(creationKey) }
    // Lose the first receipt deliberately. Resume by list, audit readback and the same persisted command.
    await call(projectsRoute, { command: creation, key: creationKey, status: 201, discard: true })
    const matching = (await call(projectsRoute)).map(state).filter(item => item.brief.title === created.brief.title)
    assert.equal(matching.length, 1)
    projectId = matching[0].id
    const projectRoute = `${projectsRoute}/${projectId}`
    const original = state(await call(projectRoute))
    const repeated = state(await call(projectsRoute, { command: creation, key: creationKey }))
    assert.equal(repeated.id, projectId)
    assert.equal(repeated.revisions.length, 1)
    const createAudit = verifyAudit(original, creationKey, 'create_project')
    assert.equal(createAudit.agentRunId, runId)
    assert.equal(createAudit.skill, skill)
    assert.equal(createAudit.skillVersion, skillVersion)
    const revisionId = original.currentRevisionId
    assert.deepEqual(original.pendingHumanGate, { kind: 'brief_review', revisionId })
    assert.match(original.revisions[0].artifact.sha256, /^[0-9a-f]{64}$/)
    assert.ok(original.revisions[0].artifact.path.startsWith('production/'))
    const byState = state(await call(`${projectRoute}/state`))
    assert.deepEqual(byState.capabilities, { createRevision: true, reviewRevision: true, cancel: true })
    assert.equal(byState.approvedRevisionId, null)
    await call(projectsRoute, {
      key: creationKey,
      command: { ...creation, brief: { ...created.brief, audience: 'A different audience.' } },
      status: 409,
      code: 'idempotency_conflict',
    })

    const reviewRoute = `${projectRoute}/revisions/${revisionId}/review`
    const agentReviewKey = `${runId}:agent-review`
    await call(reviewRoute, {
      key: agentReviewKey,
      command: { decision: 'approved', confirmed: true, actor: agent(agentReviewKey) },
      status: 403,
      code: 'human_review_required',
    })
    const gateAfterRefusal = state(await call(`${projectRoute}/state`))
    assert.deepEqual(gateAfterRefusal.pendingHumanGate, original.pendingHumanGate)
    console.log(JSON.stringify({ mode: 'apply', partial: true, projectId, revisionId, next: 'human_review', requestId: creationKey }))

    // In this disposable fixture only, exercise the protocol as a simulated human client.
    const reviewKey = `${runId}:human-review`
    await call(reviewRoute, { key: reviewKey, command: { decision: 'approved', confirmed: true } })
    const approved = state(await call(projectRoute))
    assert.equal(approved.approvedRevisionId, revisionId)
    assert.equal(approved.pendingHumanGate, null)
    verifyAudit(approved, reviewKey, 'approve_revision')

    const revisionKey = `${runId}:revision`
    const updated = { ...creation, brief: { ...created.brief, targetDurationSeconds: 540 }, expectedRevisionId: revisionId, actor: agent(revisionKey) }
    await call(`${projectRoute}/revisions`, { key: revisionKey, command: updated, status: 201 })
    await call(`${projectRoute}/revisions`, { key: revisionKey, command: updated })
    await call(`${projectRoute}/revisions`, { key: `${runId}:stale`, command: updated, status: 409, code: 'stale_revision' })
    const revised = state(await call(projectRoute))
    assert.equal(revised.revisions.length, 2)
    assert.equal(revised.stageStatus, 'pending_review')
    assert.equal(revised.approvedRevisionId, revisionId)
    assert.deepEqual(revised.revisions[0].artifact, original.revisions[0].artifact)
    verifyAudit(revised, revisionKey, 'create_revision')

    const cancelRoute = `${projectRoute}/cancel`
    const cancelKey = `${runId}:cancel`
    await call(cancelRoute, { key: cancelKey, command: { confirmed: false }, status: 400, code: 'confirmation_required' })
    const cancelCommand = { confirmed: true, reason: 'Disposable smoke fixture complete.', actor: agent(cancelKey) }
    await call(cancelRoute, { key: cancelKey, command: cancelCommand })
    await call(cancelRoute, { key: cancelKey, command: cancelCommand })
    const closed = state(await call(projectRoute))
    assert.equal(closed.status, 'cancelled')
    assert.equal(closed.pendingHumanGate, null)
    assert.deepEqual(closed.capabilities, { createRevision: false, reviewRevision: false, cancel: false })
    assert.equal(closed.revisions.length, 2)
    assert.equal(closed.approvedRevisionId, revisionId)
    assert.equal(verifyAudit(closed, cancelKey, 'cancel_project').confirmed, true)
    console.log(JSON.stringify({
      mode: 'apply', partial: false, projectId, status: closed.status, revisionCount: closed.revisions.length,
      approvedRevisionId: closed.approvedRevisionId, operations: closed.audit.length, elapsedMs: Math.round(performance.now() - started),
    }))
  }
} catch (error) {
  console.error(JSON.stringify({ mode: values.mode, partial: true, base, runId, projectId, creationKey, error: error.message }))
  throw error
}
