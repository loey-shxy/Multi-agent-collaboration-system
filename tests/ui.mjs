import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const html = await readFile(new URL('../dist/index.html', import.meta.url), 'utf8')
const roles = [1, 3, 4, 5].map((id, i) => ({
  id,
  name: ['项目经理', '程序员', '测试工程师', 'UI 设计师'][i],
  duty: '工作职责',
  prompt: '岗位提示',
}))
const now = Date.now() / 1000
const id = '20261222-103000-000001'
const event = (kind, data, role = 3) => ({ kind, role, data, cycle: 1, at: now - 20 })
const state = {
  id,
  staff: roles,
  project: { mode: 'web', roles, project: '测试项目', economy: true },
  busy: false,
  legacy: false,
  runs: [id],
  company: {
    today: { calls: 1 },
    settings: { parallel: 3, limit: 32, inputPrice: 0, outputPrice: 0, daily: 0, economy: 1 },
    calls: [],
    totals: { calls: 1, inputs: 60, outputs: 40, cost: 0, priced: 0 },
    notes: [{ id: 1, kind: 'doc', body: '共享资料', at: now }],
    usage: [{ run: id, role: '程序员', calls: 1, measured: 1, inputs: 60, outputs: 40 }],
    tokenHistory: Array.from({ length: 30 }, (_, i) => ({
      day: '2026-11-' + String(i + 1).padStart(2, '0'),
      missing: 0,
      roles: [{ role: '程序员', inputs: 60, outputs: 40 }],
    })),
  },
  events: [
    event('task', '开发测试应用', 1),
    event('assignment', { id: 3, task: '实现', deliverable: '源码', acceptance: '可启动' }, 1),
    event('output', { summary: '完成', handoff: '请验收' }),
    event('release', { commit: '123456789abcdef', files: ['index.html'] }),
    event('done', '已完成'),
  ],
}
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge' })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(5000)
  const posts = [],
    errors = []
  let offline = false
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error' && !m.text().includes('Failed to load resource')) errors.push(m.text())
  })
  await page.route('**/*', async (route) => {
    const req = route.request(),
      url = new URL(req.url())
    if (req.resourceType() === 'document')
      return route.fulfill({ body: html, contentType: 'text/html; charset=utf-8' })
    if (req.method() === 'POST') {
      const payload = req.postDataJSON()
      posts.push(payload)
      return route.fulfill({ json: { id, selected: [3], added: [] } })
    }
    if (url.pathname === '/state') return offline ? route.abort() : route.fulfill({ json: state })
    return route.abort()
  })
  const click = async (selector) => page.locator(selector).first().click()
  async function go(name) {
    await click('#nav a[href="#' + name + '"]')
    await page.waitForSelector('#nav a.active[href="#' + name + '"]')
  }
  const open = async (selector) => page.waitForSelector(selector)
  const closed = async (selector) => page.waitForSelector(selector, { state: 'hidden' })
  const expectPost = async (key, value) => {
    await page.waitForTimeout(120)
    assert.equal(posts.at(-1)?.[key], value)
  }
  await page.goto('http://127.0.0.1:8766/#home')
  await open('#dailyPlot svg')
  assert.equal(await page.textContent('.ring strong'), '700')
  await click('.chartRange button:last-child')
  assert.equal(await page.textContent('.ring strong'), '3,000')
  await click('#new')
  await click('#projectName')
  await open('.projectSuggestions li')
  assert.equal(await page.getAttribute('#projectName', 'list'), null)
  for (const selector of ['.projectChevron', '#form .el-select__caret']) {
    const drift = await page.locator(selector).evaluate((el) => {
      const arrow = el.getBoundingClientRect()
      const box = el.closest('.el-input__wrapper,.el-select__wrapper').getBoundingClientRect()
      return Math.abs(arrow.top + arrow.height / 2 - box.top - box.height / 2)
    })
    assert.ok(drift < 1)
  }
  await click('.projectChevron')
  await closed('.projectSuggestions')
  await click('.projectChevron')
  await open('.projectSuggestions li')
  await click('.projectSuggestions li')
  assert.equal(await page.inputValue('#projectName'), '测试项目')
  await click('#none')
  await click('#people label')
  assert.match(await page.textContent('#peopleCount'), /已选 1 /)
  await click('#all')
  await page.fill('#task', '开发测试应用')
  await click('#form .el-select__wrapper')
  await click('.el-select-dropdown__item:visible:last-child')
  await click('#analyze')
  await page.waitForFunction(() => document.querySelector('#peopleCount').textContent.includes('已选 1 '))
  await expectPost('economy', false)
  await click('#cancel')
  await closed('#form')
  await go('projects')
  await page.fill('#projectSearch', '开发测试')
  await click('.projectRow')
  await click('.tokens summary')
  assert.match(await page.textContent('.tokens tfoot'), /100/)
  await click('.versionFiles summary')
  assert.match(await page.textContent('.versionFiles'), /index[.]html/)
  await click('.projectActions .primary')
  await open('#baseHint')
  assert.equal(await page.inputValue('#projectName'), '测试项目')
  await click('#send')
  await expectPost('baseCommit', '123456789abcdef')
  await closed('#form')
  await go('roles')
  await click('#roles tbody .link')
  await page.fill('#roleName', '修改岗位')
  await click('#profile [type=submit]')
  await expectPost('name', '修改岗位')
  await closed('#editor')
  await click('#roles .heading .primary')
  await page.fill('#roleName', '新增测试岗位')
  await page.fill('#duty', '测试职责')
  await click('#profile [type=submit]')
  await expectPost('action', 'add')
  await closed('#editor')
  await click('#roles tbody .remove')
  await click('#confirmYes')
  await expectPost('action', 'delete')
  await closed('#confirmation')
  await go('messages')
  await click('article .heading .primary')
  await page.fill('#noteText', '消息测试')
  await click('#noteForm [type=submit]')
  await expectPost('kind', 'message')
  await closed('#noteDialog')
  await go('docs')
  await click('article .heading .primary')
  await page.setInputFiles('#importText', {
    name: 'example.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('导入资料'),
  })
  await page.waitForFunction(() => document.querySelector('#noteText').value === '导入资料')
  await click('#noteForm [type=submit]')
  await expectPost('body', '导入资料')
  await closed('#noteDialog')
  await click('article .remove')
  await click('#confirmYes')
  await expectPost('kind', 'remove')
  await closed('#confirmation')
  await go('settings')
  await click('#settingsForm .el-select__wrapper')
  await click('.el-select-dropdown__item:visible:last-child')
  await click('#settingsForm button')
  await expectPost('economy', '0')
  for (const name of ['board', 'cost', 'history']) {
    await go(name)
    await click('article .el-select__wrapper')
    await click('.el-select-dropdown__item:visible:last-child')
  }
  await page.goto('http://127.0.0.1:8766/#history/' + id + '/3')
  await open('.assignmentGrid')
  assert.equal(await page.locator('#log .speech').count(), 2)
  await page.keyboard.press('Control+k')
  await page.fill('#query', '开发测试')
  await click('#hits a')
  await closed('#quickSearch')
  await go('live')
  await open('#summary .empty')
  state.busy = true
  state.events = [
    event('task', '实时任务', 1),
    event('start', ''),
    ...Array.from({ length: 15 }, (_, i) => event('output', { summary: '进度' + i })),
  ]
  await open('#log .bubble')
  assert.equal(await page.isDisabled('#new'), true)
  const initial = await page.textContent('.timer')
  await page.waitForFunction((t) => document.querySelector('.timer').textContent !== t, initial)
  await page.locator('#log').evaluate((el) => (el.scrollTop = 0))
  state.events.push(event('output', { summary: '新消息' }))
  await open('#jumpLatest')
  await click('#jumpLatest')
  await closed('#jumpLatest')
  state.busy = false
  state.events.push(event('done', '完成'))
  await page.waitForURL('**/#/history/' + id)
  offline = true
  await open('#status.off')
  offline = false
  await open('#status .dot')
  state.id = ''
  state.runs = []
  state.events = []
  state.company.tokenHistory = []
  await go('home')
  await open('.pieBox .empty')
  await page.setViewportSize({ width: 390, height: 640 })
  await click('#new')
  await open('#form')
  assert.ok(await page.locator('#form').evaluate((el) => el.offsetHeight <= innerHeight))
  await page.fill('#projectName', '手机测试')
  await page.fill('#task', '测试')
  await click('#send')
  await expectPost('project', '手机测试')
  assert.equal(posts.at(-1).economy, true)
  assert.deepEqual(errors, [])
  console.log(
    'UI regression passed: 10 routes, dialogs, charts, history, streaming, reconnect, mobile;',
    posts.length,
    'mock writes',
  )
} finally {
  await browser.close()
}
