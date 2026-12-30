<template>
  <div class="debug-page">
    <header class="debug-header">
      <div class="brand">
        <div class="brand-mark">DBG</div>
        <div>
          <div class="brand-kicker">MODEL REQUEST INSPECTOR</div>
          <h1>请求调试台</h1>
        </div>
      </div>
      <div class="header-actions">
        <span class="live-dot" :class="{ paused: !autoRefresh }"></span>
        <span class="live-text">{{ autoRefresh ? '自动刷新' : '已暂停' }} · {{ lastUpdated || '等待首次加载' }}</span>
        <el-button size="small" @click="autoRefresh = !autoRefresh">
          {{ autoRefresh ? '暂停刷新' : '继续刷新' }}
        </el-button>
        <el-button size="small" :loading="loading" @click="loadLogs">立即刷新</el-button>
        <el-button size="small" type="danger" plain @click="clearLogs">清空日志</el-button>
        <el-button size="small" @click="router.push('/chat')">返回对话</el-button>
      </div>
    </header>

    <main class="debug-content">
      <section class="summary-grid">
        <div class="stat-card">
          <span class="stat-label">聊天请求</span>
          <strong>{{ stats.chat }}</strong>
          <em>次</em>
        </div>
        <div class="stat-card">
          <span class="stat-label">模型调用</span>
          <strong>{{ stats.llm }}</strong>
          <em>轮</em>
        </div>
        <div class="stat-card">
          <span class="stat-label">工具调用</span>
          <strong>{{ stats.tool }}</strong>
          <em>次</em>
        </div>
        <div class="stat-card" :class="{ danger: stats.error > 0 }">
          <span class="stat-label">异常记录</span>
          <strong>{{ stats.error }}</strong>
          <em>条</em>
        </div>
        <div class="stat-card">
          <span class="stat-label">日志总量</span>
          <strong>{{ stats.total }}</strong>
          <em>条</em>
        </div>
      </section>

      <p class="page-note">
        在前端发送问题后，本页会自动出现「前端输入 → 后端 /chat → 大模型请求 → 工具调用 → 响应」的完整链路。
        日志仅保存在后端内存中，重启服务或点击“清空日志”后消失。
      </p>

      <div v-if="errorMessage" class="error-banner">
        <strong>调试日志接口连接失败</strong>
        <span>{{ errorMessage }}</span>
        <el-button size="small" @click="loadLogs">重试</el-button>
      </div>

      <div v-if="!groups.length" class="empty-state">
        <div class="empty-mark">DBG</div>
        <h2>还没有调试日志</h2>
        <p>回到聊天页发送一个问题，这里会记录前端输入、后端发给大模型的请求、模型响应、工具调用和状态码。</p>
        <el-button type="primary" @click="router.push('/chat')">去聊天页</el-button>
      </div>

      <section v-for="group in groups" :key="group.key" class="session-card">
        <div class="session-head">
          <div class="session-question">
            <span class="q-mark">Q</span>
            <span class="q-text">{{ group.question }}</span>
          </div>
          <div class="session-meta">
            <span class="status-pill" :class="group.status">{{ group.statusLabel }}</span>
            <span v-if="group.historyId" class="meta-chip">history #{{ group.historyId }}</span>
            <span class="meta-text">{{ group.time }}</span>
            <span v-if="group.duration !== null && group.duration !== undefined" class="meta-text">
              总耗时 {{ formatDuration(group.duration) }}
            </span>
          </div>
        </div>

        <div class="timeline">
          <article
            v-for="ev in group.events"
            :key="ev.id"
            class="event-card"
            :class="[ev.kind, ev.status]"
          >
            <button type="button" class="event-head" @click="toggleEvent(ev.id)">
              <span class="event-left">
                <span class="kind-tag" :class="ev.kind">{{ kindLabel(ev.kind) }}</span>
                <span class="event-title">{{ ev.title }}</span>
                <span v-if="ev.kind === 'llm'" class="event-sub">
                  第 {{ ev.round }} 轮 · {{ ev.model || '未知模型' }}
                </span>
                <span v-if="ev.kind === 'tool'" class="event-sub">{{ ev.tool || '未知工具' }}</span>
              </span>
              <span class="event-right">
                <span class="http-code" :class="codeClass(ev.status_code)">
                  {{ ev.status_code ?? '—' }}
                </span>
                <span class="event-duration">{{ formatDuration(ev.duration_ms) }}</span>
                <span class="event-status" :class="ev.status">{{ statusLabel(ev.status) }}</span>
                <span class="chevron">{{ isCollapsed(ev.id) ? '▸' : '▾' }}</span>
              </span>
            </button>

            <div v-show="!isCollapsed(ev.id)" class="event-body">
              <!-- 前端输入 / 后端聊天响应 -->
              <div v-if="ev.kind === 'chat'" class="io-grid">
                <div class="io-panel">
                  <div class="panel-heading">前端输入</div>
                  <div class="question-box">{{ ev.request?.input || '—' }}</div>
                  <dl class="kv-list">
                    <div><dt>method</dt><dd>{{ ev.request?.method }} {{ ev.request?.path }}</dd></div>
                    <div><dt>question</dt><dd>{{ ev.request?.query?.question }}</dd></div>
                    <div><dt>parent_id</dt><dd>{{ ev.request?.query?.parent_id }}</dd></div>
                    <div><dt>username</dt><dd>{{ ev.request?.username }}</dd></div>
                    <div><dt>accept</dt><dd>{{ ev.request?.accept }}</dd></div>
                  </dl>
                </div>
                <div class="io-panel">
                  <div class="panel-heading">后端响应（SSE）</div>
                  <div class="answer-box">{{ ev.response?.answer || '（等待响应…）' }}</div>
                  <dl class="kv-list">
                    <div><dt>status_code</dt><dd>{{ ev.status_code ?? '—' }}</dd></div>
                    <div><dt>history_id</dt><dd>{{ ev.response?.history_id ?? '—' }}</dd></div>
                    <div><dt>had_error</dt><dd>{{ ev.response?.had_error ?? '—' }}</dd></div>
                    <div><dt>tool_calls</dt><dd>{{ ev.response?.tool_calls_count ?? '—' }}</dd></div>
                    <div><dt>rounds</dt><dd>{{ ev.response?.rounds ?? '—' }}</dd></div>
                  </dl>
                </div>
              </div>

              <!-- 后端发给大模型的请求 / 模型响应 -->
              <template v-else-if="ev.kind === 'llm'">
                <div class="llm-meta">
                  <span>model <b>{{ ev.request?.model || '—' }}</b></span>
                  <span>tools <b>{{ ev.request?.tools_count ?? '—' }}</b></span>
                  <span>tool_choice <b>{{ ev.request?.tool_choice || '—' }}</b></span>
                  <span>stream <b>{{ ev.request?.stream ? 'true' : 'false' }}</b></span>
                  <span>temperature <b>{{ ev.request?.temperature ?? '—' }}</b></span>
                </div>
                <div class="io-grid">
                  <div class="io-panel">
                    <div class="panel-heading">
                      发送给大模型的请求（{{ (ev.request?.messages || []).length }} 条消息）
                    </div>
                    <div class="messages">
                      <div
                        v-for="(message, mi) in ev.request?.messages || []"
                        :key="mi"
                        class="message-row"
                      >
                        <span class="role-tag" :class="message.role">{{ message.role }}</span>
                        <pre class="message-text">{{ message.content || '（空）' }}</pre>
                        <pre v-if="message.tool_calls && message.tool_calls.length" class="message-extra">{{ pretty(message.tool_calls) }}</pre>
                      </div>
                    </div>
                  </div>
                  <div class="io-panel">
                    <div class="panel-heading">模型响应</div>
                    <pre v-if="ev.response?.content" class="response-text">{{ ev.response.content }}</pre>
                    <details v-if="ev.response?.tool_calls && ev.response.tool_calls.length" class="tool-call-details">
                      <summary>模型决定调用 {{ ev.response.tool_calls.length }} 个工具</summary>
                      <pre class="response-extra">{{ pretty(ev.response.tool_calls) }}</pre>
                    </details>
                    <div
                      v-if="!ev.response?.content && !(ev.response?.tool_calls && ev.response.tool_calls.length)"
                      class="placeholder"
                    >
                      {{ ev.status === 'running' ? '等待模型响应…' : '本轮没有文本响应' }}
                    </div>
                  </div>
                </div>
              </template>

              <!-- 工具调用 -->
              <template v-else-if="ev.kind === 'tool'">
                <div class="io-grid">
                  <div class="io-panel">
                    <div class="panel-heading">工具入参</div>
                    <pre class="response-text">{{ pretty(ev.request?.args ?? {}) }}</pre>
                  </div>
                  <div class="io-panel">
                    <div class="panel-heading">工具结果</div>
                    <pre class="response-text">{{ pretty(ev.response?.result ?? {}) }}</pre>
                  </div>
                </div>
              </template>

              <!-- 其他事件 -->
              <template v-else>
                <div class="io-grid">
                  <div class="io-panel">
                    <div class="panel-heading">请求</div>
                    <pre class="response-text">{{ pretty(ev.request) }}</pre>
                  </div>
                  <div class="io-panel">
                    <div class="panel-heading">响应</div>
                    <pre class="response-text">{{ pretty(ev.response) }}</pre>
                  </div>
                </div>
              </template>

              <div v-if="ev.error" class="error-box">
                <strong>错误</strong>
                <span>{{ ev.error }}</span>
              </div>

              <details class="raw-box">
                <summary>原始 JSON</summary>
                <pre>{{ pretty({ request: ev.request, response: ev.response, error: ev.error }) }}</pre>
              </details>
            </div>
          </article>
        </div>
      </section>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

const API_BASE = 'http://localhost:8001/debug'
const router = useRouter()

const events = ref([])
const total = ref(0)
const loading = ref(false)
const autoRefresh = ref(true)
const lastUpdated = ref('')
const errorMessage = ref('')
const collapsedIds = ref([])
let timer = null

function pretty(value) {
  try {
    return JSON.stringify(value, null, 2) ?? '—'
  } catch {
    return String(value)
  }
}

function formatDuration(ms) {
  if (ms === null || ms === undefined) return '—'
  if (ms < 1000) return `${ms} ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(2)} s`
  return `${Math.floor(ms / 60000)} 分 ${Math.round((ms % 60000) / 1000)} 秒`
}

function kindLabel(kind) {
  return { chat: '前端 / 后端', llm: '后端 → 大模型', tool: '工具调用' }[kind] || kind
}

function statusLabel(status) {
  return { success: '成功', error: '失败', running: '进行中' }[status] || status || '—'
}

function codeClass(code) {
  if (!code) return 'none'
  if (code >= 500) return 'server-error'
  if (code >= 400) return 'client-error'
  return 'ok'
}

function isCollapsed(id) {
  return collapsedIds.value.includes(id)
}

function toggleEvent(id) {
  if (isCollapsed(id)) {
    collapsedIds.value = collapsedIds.value.filter((item) => item !== id)
  } else {
    collapsedIds.value = [...collapsedIds.value, id]
  }
}

const stats = computed(() => {
  const list = events.value
  return {
    chat: list.filter((event) => event.kind === 'chat').length,
    llm: list.filter((event) => event.kind === 'llm').length,
    tool: list.filter((event) => event.kind === 'tool').length,
    error: list.filter((event) => event.status === 'error').length,
    total: total.value || list.length
  }
})

const groups = computed(() => {
  const map = new Map()
  for (const event of events.value) {
    const key = event.trace_id || '__other__'
    if (!map.has(key)) map.set(key, { key, events: [] })
    map.get(key).events.push(event)
  }

  const result = []
  for (const group of map.values()) {
    group.events.sort((a, b) => a.id - b.id)
    const root = group.events.find((event) => event.kind === 'chat') || null
    const lastEvent = group.events[group.events.length - 1]
    if (group.key === '__other__') {
      group.question = '后台其他模型 / 工具调用'
      group.time = group.events[0]?.ts || ''
      group.status = group.events.some((event) => event.status === 'error') ? 'error' : 'success'
      group.duration = null
      group.historyId = null
    } else {
      group.question = root?.request?.input || root?.request?.query?.question || '聊天请求'
      group.time = root?.ts || group.events[0]?.ts || ''
      group.status = root?.status || 'running'
      group.duration = root?.duration_ms ?? null
      group.historyId = root?.response?.history_id ?? null
    }
    group.statusLabel = statusLabel(group.status)
    group.lastId = lastEvent?.id || 0
    result.push(group)
  }
  return result.sort((a, b) => b.lastId - a.lastId)
})

async function loadLogs() {
  if (loading.value) return
  loading.value = true
  try {
    const response = await fetch(`${API_BASE}/logs?limit=160`)
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const json = await response.json()
    events.value = json.data?.events || []
    total.value = json.data?.total || events.value.length
    lastUpdated.value = json.data?.server_time || new Date().toLocaleTimeString()
    errorMessage.value = ''
  } catch (error) {
    errorMessage.value = `${error?.message || '未知错误'}，请确认后端 8001 是否运行`
  } finally {
    loading.value = false
  }
}

async function clearLogs() {
  try {
    await ElMessageBox.confirm('确定清空调试日志吗？只会清除内存里的日志，不影响聊天历史和数据库。', '清空日志', {
      type: 'warning',
      confirmButtonText: '清空',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  try {
    const response = await fetch(`${API_BASE}/logs`, { method: 'DELETE' })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    events.value = []
    total.value = 0
    lastUpdated.value = new Date().toLocaleTimeString()
    ElMessage.success('调试日志已清空')
  } catch (error) {
    ElMessage.error(`清空失败：${error?.message || '未知错误'}`)
  }
}

onMounted(() => {
  loadLogs()
  timer = setInterval(() => {
    if (autoRefresh.value && document.visibilityState === 'visible') loadLogs()
  }, 1500)
})

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.debug-page {
  min-height: 100vh;
  background:
    radial-gradient(circle at 8% 0%, rgba(200, 155, 60, 0.12), transparent 30%),
    radial-gradient(circle at 94% 12%, rgba(47, 107, 94, 0.1), transparent 28%),
    var(--heritage-bg);
  color: var(--heritage-ink);
}

.debug-header {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 14px 30px;
  background: rgba(255, 253, 248, 0.94);
  border-bottom: 1px solid var(--heritage-line);
  backdrop-filter: blur(12px);
}

.brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.brand-mark {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #173f38, #2f6b5e);
  color: #e6c575;
  font-family: Consolas, 'Courier New', monospace;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.04em;
  box-shadow: 0 8px 20px rgba(23, 63, 56, 0.25);
}

.brand-kicker {
  color: var(--heritage-terracotta);
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.16em;
  margin-bottom: 4px;
}

.brand h1 {
  margin: 0;
  font-size: 25px;
  letter-spacing: 0.02em;
}

.header-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 10px;
}

.live-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #2f8f6a;
  box-shadow: 0 0 0 4px rgba(47, 143, 106, 0.13);
}

.live-dot.paused {
  background: #b8a98c;
  box-shadow: 0 0 0 4px rgba(184, 169, 140, 0.14);
}

.live-text {
  color: var(--heritage-muted);
  font-size: 12px;
}

.debug-content {
  width: min(1400px, 100%);
  margin: 0 auto;
  padding: 26px 26px 60px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
}

.stat-card {
  display: flex;
  align-items: baseline;
  gap: 4px;
  padding: 16px 20px;
  background: var(--heritage-surface);
  border: 1px solid var(--heritage-line);
  border-radius: 14px;
  box-shadow: 0 6px 18px rgba(68, 54, 32, 0.04);
}

.stat-label {
  flex: 1;
  color: var(--heritage-muted);
  font-size: 12px;
}

.stat-card strong {
  font-size: 26px;
  letter-spacing: -0.02em;
  color: #1d4f45;
}

.stat-card em {
  font-style: normal;
  font-size: 11px;
  color: var(--heritage-muted);
}

.stat-card.danger strong {
  color: #b3402f;
}

.page-note {
  margin: 16px 2px 20px;
  color: #7a7060;
  font-size: 12px;
  line-height: 1.8;
}

.error-banner {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 13px 18px;
  margin-bottom: 18px;
  color: #8d2c1f;
  background: #fcebe7;
  border: 1px solid #efc2b8;
  border-radius: 12px;
  font-size: 13px;
}

.empty-state {
  padding: 70px 20px;
  text-align: center;
  background: var(--heritage-surface);
  border: 1px dashed #d8c9b1;
  border-radius: 20px;
}

.empty-mark {
  width: 66px;
  height: 66px;
  margin: 0 auto 16px;
  border-radius: 20px;
  display: grid;
  place-items: center;
  background: #e9f1ee;
  color: #2f6b5e;
  font-family: Consolas, monospace;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.empty-state h2 {
  margin: 0 0 8px;
  font-size: 21px;
}

.empty-state p {
  margin: 0 auto 20px;
  max-width: 620px;
  color: var(--heritage-muted);
  line-height: 1.8;
  font-size: 13px;
}

.session-card {
  margin-bottom: 22px;
  background: var(--heritage-surface);
  border: 1px solid var(--heritage-line);
  border-radius: 18px;
  overflow: hidden;
  box-shadow: 0 12px 30px rgba(63, 50, 31, 0.06);
}

.session-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 17px 22px;
  background: linear-gradient(110deg, #f8f4eb 0%, #fffdf8 72%);
  border-bottom: 1px solid var(--heritage-line);
}

.session-question {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  min-width: 0;
  flex: 1;
  font-size: 16px;
  font-weight: 700;
  line-height: 1.55;
}

.q-mark {
  width: 25px;
  height: 25px;
  border-radius: 8px;
  display: inline-grid;
  place-items: center;
  flex-shrink: 0;
  background: #2f6b5e;
  color: #fff8ea;
  font-family: Georgia, serif;
  font-size: 15px;
}

.q-text {
  word-break: break-word;
}

.session-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.status-pill,
.meta-chip {
  padding: 4px 9px;
  border-radius: 999px;
  font-size: 11px;
  line-height: 1.4;
}

.status-pill.success {
  color: #1d6b4d;
  background: #e4f3eb;
}

.status-pill.error {
  color: #a43628;
  background: #fbe7e2;
}

.status-pill.running {
  color: #2d5f8f;
  background: #e5eff9;
}

.meta-chip {
  color: #665a44;
  background: #efe8d9;
}

.meta-text {
  color: #8b8170;
  font-size: 11px;
}

.timeline {
  padding: 18px 22px 20px 34px;
  position: relative;
}

.timeline::before {
  content: '';
  position: absolute;
  left: 26px;
  top: 22px;
  bottom: 22px;
  width: 2px;
  background: #e1d6c3;
}

.event-card {
  position: relative;
  margin-bottom: 12px;
  border: 1px solid #e8dfd0;
  border-radius: 12px;
  background: #fffdf9;
  transition: box-shadow 0.18s ease, border-color 0.18s ease;
}

.event-card:last-child {
  margin-bottom: 0;
}

.event-card::before {
  content: '';
  position: absolute;
  left: -13px;
  top: 20px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #2f6b5e;
  border: 2px solid #fffdf8;
  box-shadow: 0 0 0 2px #d8c9b1;
}

.event-card.error {
  border-color: #e7b3a8;
  background: #fffaf8;
}

.event-card.error::before {
  background: #c24a35;
}

.event-card.running::before {
  background: #3b75ad;
}

.event-card:hover {
  border-color: #d6c5aa;
  box-shadow: 0 5px 16px rgba(68, 54, 32, 0.06);
}

.event-head {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 15px;
  border: 0;
  background: transparent;
  color: inherit;
  text-align: left;
  font: inherit;
  cursor: pointer;
}

.event-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  min-width: 0;
}

.kind-tag {
  padding: 3px 8px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.05em;
}

.kind-tag.chat {
  color: #1f584c;
  background: #e5f0ec;
}

.kind-tag.llm {
  color: #31578b;
  background: #eaf0fa;
}

.kind-tag.tool {
  color: #8a621b;
  background: #f9efd9;
}

.event-title {
  font-size: 13px;
  font-weight: 700;
}

.event-sub {
  color: #8b8170;
  font-size: 11px;
}

.event-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.http-code {
  min-width: 36px;
  padding: 2px 6px;
  border-radius: 6px;
  text-align: center;
  font-family: Consolas, 'Courier New', monospace;
  font-size: 11px;
  font-weight: 700;
}

.http-code.ok {
  color: #1d6b4d;
  background: #e4f3eb;
}

.http-code.client-error,
.http-code.server-error {
  color: #a43628;
  background: #fbe7e2;
}

.http-code.none {
  color: #8b8170;
  background: #f0ebe0;
}

.event-duration,
.event-status {
  color: #8b8170;
  font-size: 11px;
}

.event-status.error {
  color: #b3402f;
}

.event-status.running {
  color: #2d5f8f;
}

.chevron {
  color: #9d917d;
  font-size: 14px;
}

.event-body {
  padding: 0 15px 15px;
  border-top: 1px dashed #e8dfd0;
}

.io-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 14px;
  margin-top: 13px;
}

.io-panel {
  min-width: 0;
  padding: 13px 14px;
  background: #fbf7ee;
  border: 1px solid #ebe1d0;
  border-radius: 10px;
}

.panel-heading {
  margin-bottom: 9px;
  color: #6f6452;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.05em;
}

.question-box {
  padding: 10px 12px;
  margin-bottom: 10px;
  background: #eaf4f1;
  border-left: 3px solid #2f6b5e;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.7;
  word-break: break-word;
}

.answer-box {
  padding: 10px 12px;
  margin-bottom: 10px;
  max-height: 260px;
  overflow: auto;
  background: #fff;
  border: 1px solid #e3d9c7;
  border-radius: 8px;
  font-size: 13px;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-word;
}

.kv-list {
  display: grid;
  gap: 5px;
  margin: 0;
}

.kv-list > div {
  display: flex;
  gap: 10px;
  font-size: 11px;
  line-height: 1.6;
}

.kv-list dt {
  width: 96px;
  flex-shrink: 0;
  color: #8a7f6c;
  font-family: Consolas, 'Courier New', monospace;
}

.kv-list dd {
  margin: 0;
  min-width: 0;
  color: #3d4a44;
  font-family: Consolas, 'Courier New', monospace;
  word-break: break-word;
}

.llm-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  padding-top: 12px;
  color: #8b8170;
  font-size: 11px;
}

.llm-meta b {
  color: #3d4a44;
  font-family: Consolas, 'Courier New', monospace;
  font-weight: 600;
}

.messages {
  display: grid;
  gap: 9px;
  max-height: 520px;
  overflow: auto;
  padding-right: 3px;
}

.message-row {
  display: grid;
  grid-template-columns: 76px minmax(0, 1fr);
  gap: 9px;
  align-items: start;
}

.role-tag {
  display: inline-block;
  padding: 3px 6px;
  border-radius: 5px;
  text-align: center;
  font-family: Consolas, 'Courier New', monospace;
  font-size: 10px;
  font-weight: 700;
}

.role-tag.system {
  color: #6b4a16;
  background: #f6e7c8;
}

.role-tag.user,
.role-tag.human {
  color: #1f584c;
  background: #dff0eb;
}

.role-tag.assistant,
.role-tag.ai {
  color: #31578b;
  background: #e5edf9;
}

.role-tag.tool {
  color: #7b4a8f;
  background: #f0e5f6;
}

.message-text,
.message-extra,
.response-text,
.response-extra,
.raw-box pre,
.tool-call-details pre {
  margin: 0;
  font-family: Consolas, 'SFMono-Regular', 'Courier New', monospace;
  font-size: 11.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.message-text {
  max-height: 220px;
  overflow: auto;
  padding: 7px 9px;
  color: #33443f;
  background: #fff;
  border: 1px solid #e6ddcd;
  border-radius: 6px;
}

.message-extra {
  grid-column: 2;
  padding: 7px 9px;
  color: #6b4a16;
  background: #fbf1de;
  border-radius: 6px;
}

.response-text {
  padding: 8px 9px;
  max-height: 320px;
  overflow: auto;
  color: #33443f;
  background: #fff;
  border: 1px solid #e6ddcd;
  border-radius: 6px;
}

.response-extra {
  margin-top: 8px;
  padding: 8px 9px;
  max-height: 240px;
  overflow: auto;
  color: #4d3c1e;
  background: #fbf1de;
  border-radius: 6px;
}

.response-text,
.response-extra {
  white-space: pre-wrap;
}

.placeholder {
  padding: 12px 2px;
  color: #9d917d;
  font-size: 12px;
}

.tool-call-details {
  margin-top: 10px;
  font-size: 11px;
  color: #6b5b41;
}

.tool-call-details summary {
  cursor: pointer;
  margin-bottom: 6px;
}

.error-box {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  margin-top: 12px;
  padding: 10px 12px;
  color: #8d2c1f;
  background: #fcebe7;
  border: 1px solid #efc2b8;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.6;
  word-break: break-word;
}

.error-box strong {
  flex-shrink: 0;
}

.raw-box {
  margin-top: 12px;
  font-size: 11px;
  color: #8b8170;
}

.raw-box summary {
  cursor: pointer;
  margin-bottom: 6px;
}

.raw-box pre {
  padding: 10px 12px;
  max-height: 320px;
  overflow: auto;
  color: #4c5a55;
  background: #f2ede2;
  border-radius: 7px;
}

@media (max-width: 1080px) {
  .summary-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .io-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .debug-header {
    position: static;
    align-items: flex-start;
    flex-direction: column;
    padding: 14px 16px;
  }
  .debug-content {
    padding: 18px 12px 40px;
  }
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .session-head {
    padding: 14px;
  }
  .timeline {
    padding: 14px 12px 14px 28px;
  }
  .timeline::before {
    left: 20px;
  }
  .event-card::before {
    left: -12px;
  }
  .message-row {
    grid-template-columns: 1fr;
  }
  .message-extra {
    grid-column: 1;
  }
}
</style>
