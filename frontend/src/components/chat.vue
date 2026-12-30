<template>
  <div class="chat-container">
    <!-- 左侧历史记录栏 -->
    <aside class="sidebar">
      <div class="sidebar-header">
        <div class="sidebar-logo">
          <el-icon :size="22"><ChatDotRound /></el-icon>
          <span class="sidebar-title">世界遗产智能体</span>
        </div>
        <el-button class="new-chat-btn" round size="small" type="primary" @click="newChat">
          <el-icon :size="16"><Plus /></el-icon>
          <span>新对话</span>
        </el-button>
      </div>

      <div class="sidebar-nav">
        <el-button class="dashboard-btn" :icon="TrendCharts" @click="goDashboard">
          时空数据看板
        </el-button>
        <el-button class="dashboard-btn data-nav-btn" :icon="DataAnalysis" @click="goDataPage">
          遗产查询与管理
        </el-button>
        <el-button class="dashboard-btn debug-nav-btn" :icon="Monitor" @click="router.push('/debug')">
          请求调试台
        </el-button>
      </div>

      <div class="sidebar-search">
        <el-input
          v-model="searchKeyword"
          :prefix-icon="Search"
          clearable
          placeholder="搜索历史记录..."
          size="small"
        />
      </div>

      <div class="history-list">
        <div v-if="filteredHistoryList.length === 0" class="history-empty">
          <el-icon :size="28"><ChatLineSquare /></el-icon>
          <p>暂无历史记录</p>
          <span>开始对话后会自动保存</span>
        </div>

        <div
          v-for="item in filteredHistoryList"
          :key="item.historyId"
          :class="['history-item', { active: activeHistoryId === item.historyId }]"
          @click="conversationLog(item.historyId)"
        >
          <el-icon :size="16" class="history-icon"><ChatLineSquare /></el-icon>
          <div class="history-content">
            <span class="history-title">{{ item.title }}</span>
            <span class="history-time">{{ item.time }}</span>
          </div>
          <el-icon
            class="history-delete"
            :size="14"
            @click.stop="deleteHistory(item.historyId)"
          >
            <Delete />
          </el-icon>
        </div>
      </div>

      <div class="sidebar-footer">
        <div class="user-info">
          <el-avatar :size="32" class="user-avatar">
            {{ username.charAt(0).toUpperCase() }}
          </el-avatar>
          <span class="user-name">{{ username }}</span>
        </div>
        <div class="footer-actions">
          <el-tooltip content="重置对话" placement="top">
            <el-button :icon="Refresh" circle size="small" @click="newChat" />
          </el-tooltip>
          <el-tooltip content="退出登录" placement="top">
            <el-button :icon="SwitchButton" circle size="small" @click="handleLogout" />
          </el-tooltip>
        </div>
      </div>
    </aside>

    <!-- 右侧主聊天区域 -->
    <main class="main-area">
      <header class="chat-header">
        <div class="header-left">
          <el-icon :size="20" class="header-icon"><ChatDotRound /></el-icon>
          <span class="header-title">世界遗产时空图谱智能体</span>
        </div>
        <div class="header-right">
          <el-tooltip content="打开时空数据看板" placement="bottom">
            <el-button :icon="TrendCharts" circle class="header-btn" size="small" @click="goDashboard" />
          </el-tooltip>
          <el-tooltip content="清空当前对话" placement="bottom">
            <el-button :icon="Delete" circle class="header-btn" size="small" @click="newChat" />
          </el-tooltip>
        </div>
      </header>

      <div ref="messageAreaRef" class="message-area">
        <div v-if="messages.length === 0" class="empty-state">
          <div class="empty-icon">
            <el-icon :size="64"><ChatDotRound /></el-icon>
          </div>
          <h2 class="empty-title">你好，{{ username }}</h2>
          <p class="empty-desc">我可以帮你查询 UNESCO 世界遗产的列入年份、类别、国家与年度分布。</p>
          <div class="quick-prompts">
            <div
              v-for="(prompt, idx) in quickPrompts"
              :key="idx"
              class="prompt-chip"
              @click="sendPrompt(prompt.text)"
            >
              <el-icon :size="14"><Sunny /></el-icon>
              <span>{{ prompt.text }}</span>
            </div>
          </div>
        </div>

        <div
          v-for="(item, index) in messages"
          :key="index"
          :class="item.role"
          class="message-item"
        >
          <div class="message-avatar">
            <el-avatar v-if="item.role === 'user'" :size="36">
              {{ username.charAt(0).toUpperCase() }}
            </el-avatar>
            <el-avatar v-else :size="36" class="ai-avatar"> AI </el-avatar>
          </div>
          <div class="message-body">
            <div class="message-role-name">
              {{ item.role === 'user' ? username : '世界遗产智能体' }}
            </div>
            <div class="message-bubble">
              <div class="message-content" v-html="formatMessage(item.content)"></div>
            </div>
          </div>
        </div>
      </div>

      <footer class="input-area">
        <div class="input-wrapper">
          <div class="input-row">
            <el-input
              v-model="question"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 4 }"
              :disabled="isLoading"
              placeholder="输入你的世界遗产问题，按 Enter 发送，Shift+Enter 换行..."
              class="chat-textarea"
              @keydown.enter.exact.prevent="chat"
            />
            <el-button
              :disabled="isLoading || !question.trim()"
              :icon="Promotion"
              circle
              class="send-btn"
              type="primary"
              @click="chat"
            />
          </div>
          <p class="input-hint">回答基于 UNESCO whc001 图谱，仅供课程演示；年份为列入年份，请以 UNESCO 官网为准</p>
        </div>
      </footer>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ChatDotRound,
  ChatLineSquare,
  Plus,
  Search,
  Delete,
  Promotion,
  Sunny,
  Refresh,
  SwitchButton,
  TrendCharts,
  DataAnalysis,
  Monitor
} from '@element-plus/icons-vue'
import { marked } from 'marked'
import { authHeaders, clearAuth, getToken, getUsername } from '../utils/auth'

// ===== 后端地址 =====
const API_BASE = 'http://localhost:8001/chat'

// ===== 路由 =====
const router = useRouter()
const route = useRoute()

// ===== 用户 & 输入 =====
// 从 localStorage 读取登录时写入的用户名（兜底 query / 默认 'cc'）
const username = ref(
  getUsername() ||
  (typeof route.query.username === 'string' ? route.query.username.trim() : '') ||
  '游客'
)
const question = ref('')
const messages = ref([])
const isLoading = ref(false)

// ===== 多轮对话 ID 管理 =====
// currentHistoryId：当前对话链【最新一条】的 history_id，下一轮作为 parent_id 传给后端
const currentHistoryId = ref(0)
// activeHistoryId：左侧历史菜单【根节点】的 history_id，用于高亮选中
const activeHistoryId = ref(null)

// ===== 历史记录菜单 =====
const searchKeyword = ref('')
const historyList = ref([]) // [{ historyId, title, time }]

const filteredHistoryList = computed(() => {
  if (!searchKeyword.value) return historyList.value
  return historyList.value.filter(item =>
    item.title.toLowerCase().includes(searchKeyword.value.toLowerCase())
  )
})

// ===== 快捷提示 =====
const quickPrompts = ref([
  { text: '长城是哪一年列入世界遗产的？' },
  { text: '中国有哪些自然遗产？' },
  { text: '2000年以后列入的世界遗产有哪些？' },
  { text: '丝绸之路：长安—天山廊道路网涉及哪些国家？' },
  { text: '离吴哥窟最近的三处世界遗产是什么？' }
])

// ===== DOM & SSE =====
const messageAreaRef = ref(null)
let currentEs = null

// ========== 工具函数 ==========
function scrollToBottom() {
  nextTick(() => {
    if (messageAreaRef.value) {
      messageAreaRef.value.scrollTop = messageAreaRef.value.scrollHeight
    }
  })
}

function formatMessage(content) {
  if (!content || typeof content !== 'string') return ''
  return marked.parse(content, { breaks: true, gfm: true })
}

function closeCurrentStream() {
  if (currentEs) {
    currentEs.close()
    currentEs = null
  }
  isLoading.value = false
}

function redirectToLogin(message = '登录已过期，请重新登录') {
  closeCurrentStream()
  clearAuth()
  if (router.currentRoute.value.path !== '/') {
    router.push('/')
  }
  ElMessage.warning(message)
}

function handleUnauthorized(response) {
  if (response.status === 401) {
    redirectToLogin()
    return true
  }
  return false
}

async function isSessionRejected() {
  try {
    const res = await fetch(`${API_BASE}/queryHistoryMenu`, { headers: authHeaders() })
    return res.status === 401
  } catch {
    return false
  }
}

// 后端时间 yyyy-MM-dd HH:mm:ss → 12-27 14:40
function shortTime(t) {
  if (!t) return ''
  const s = String(t)
  if (s.length >= 16) return s.slice(5, 16)
  return s
}

// 插入或更新左侧历史菜单
function upsertHistoryItem(historyId, title, time) {
  if (!historyId) return
  const idx = historyList.value.findIndex(x => x.historyId === historyId)
  const item = {
    historyId,
    title: title || '未命名对话',
    time: time
      ? shortTime(time)
      : new Date()
          .toLocaleString('zh-CN', { hour12: false })
          .replace(/\//g, '-')
          .slice(5, 16)
  }
  if (idx >= 0) {
    historyList.value[idx] = item
  } else {
    historyList.value.unshift(item)
  }
}

// ========== 加载历史菜单 ==========
async function loadHistoryList() {
  try {
    const res = await fetch(`${API_BASE}/queryHistoryMenu`, {
      headers: authHeaders()
    })
    if (handleUnauthorized(res)) return
    const json = await res.json()
    if (json.code === 200 && Array.isArray(json.data)) {
      historyList.value = json.data.map(row => ({
        historyId: row.historyId,
        title: row.title || '未命名对话',
        time: shortTime(row.time)
      }))
    }
  } catch (e) {
    console.warn('加载历史菜单失败:', e)
  }
}

onMounted(() => {
  loadHistoryList()
})

onBeforeUnmount(() => {
  closeCurrentStream()
})

// ========== 聊天核心（SSE 流式） ==========
function chat() {
  const myQuestion = question.value.trim()
  if (!myQuestion) return ElMessage.warning('请输入内容')
  if (isLoading.value) return

  closeCurrentStream()
  isLoading.value = true
  question.value = ''

  messages.value.push({ role: 'user', content: myQuestion })
  messages.value.push({ role: 'assistant', content: '' })
  scrollToBottom()

  const aiMsgIndex = messages.value.length - 1
  let result = ''
  let finished = false

  // 记录本轮发送的 parent_id（0 表示新对话第一轮）
  const sentParentId = currentHistoryId.value || 0
  const token = getToken()
  if (!token) {
    redirectToLogin()
    return
  }

  const params = new URLSearchParams({
    question: myQuestion,
    parent_id: String(sentParentId),
    access_token: token
  })

  const es = new EventSource(`${API_BASE}?${params.toString()}`)
  currentEs = es

  const finishStream = () => {
    if (finished) return
    finished = true
    es.close()
    if (currentEs === es) currentEs = null
    isLoading.value = false
    scrollToBottom()
  }

  es.onmessage = (e) => {
    const rawData = e.data
    if (rawData === '[DONE]') {
      finishStream()
      return
    }

    let parsed
    try {
      parsed = JSON.parse(rawData)
    } catch {
      result += rawData
      messages.value[aiMsgIndex].content = result
      scrollToBottom()
      return
    }

    let newHistoryId = parsed.history_id || parsed._saved_history_id || null
    let chunk = parsed.content

    if (chunk && typeof chunk === 'object') {
      newHistoryId =
        newHistoryId || chunk._saved_history_id || chunk.history_id || null
      chunk = ''
    }

    if (newHistoryId) {
      currentHistoryId.value = newHistoryId
      if (sentParentId === 0) {
        activeHistoryId.value = newHistoryId
        upsertHistoryItem(newHistoryId, myQuestion)
      }
    }

    if (chunk === '[DONE]') {
      finishStream()
      return
    }

    if (typeof chunk === 'string' && chunk) {
      result += chunk
      messages.value[aiMsgIndex].content = result
      scrollToBottom()
    }
  }

  es.onerror = (err) => {
    console.error('SSE Error:', err)
    if (finished) return
    finished = true
    es.close()
    if (currentEs === es) currentEs = null
    isLoading.value = false
    if (!result) {
      const currentIndex = aiMsgIndex
      messages.value[currentIndex].content = '正在检查登录状态…'
      isSessionRejected().then((rejected) => {
        if (rejected) {
          redirectToLogin()
        } else {
          messages.value[currentIndex].content =
            '抱歉，服务器连接失败或中断，请检查后端是否启动。'
        }
        scrollToBottom()
      })
    }
    scrollToBottom()
  }
}

function sendPrompt(text) {
  question.value = text
  chat()
}

function goDashboard() {
  router.push('/dashboard')
}

function goDataPage() {
  router.push('/data')
}

// ========== 新对话 ==========
function newChat() {
  closeCurrentStream()
  messages.value = []
  question.value = ''
  currentHistoryId.value = 0
  activeHistoryId.value = null
  scrollToBottom()
}

// ========== 点击历史记录：还原整条对话链 ==========
async function conversationLog(historyId) {
  if (!historyId) return
  closeCurrentStream()

  activeHistoryId.value = historyId

  try {
    const res = await fetch(`${API_BASE}/conversationLog?historyId=${historyId}`, {
      headers: authHeaders()
    })
    if (handleUnauthorized(res)) return
    const json = await res.json()

    if (json.code === 200 && Array.isArray(json.data)) {
      messages.value = json.data
      currentHistoryId.value = json.lastHistoryId || historyId
      scrollToBottom()
    } else {
      ElMessage.warning(json.msg || '加载历史记录失败')
    }
  } catch (e) {
    console.error('加载历史详情失败:', e)
    ElMessage.error('加载历史记录失败')
  }
}

// ========== 删除历史记录 ==========
async function deleteHistory(historyId) {
  try {
    await ElMessageBox.confirm('确定删除这条对话记录及其后续所有对话吗？', '提示', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }

  try {
    const res = await fetch(`${API_BASE}/handleDelete?historyId=${historyId}`, {
      headers: authHeaders()
    })
    if (handleUnauthorized(res)) return
    const json = await res.json()

    if (json.code === 200) {
      historyList.value = historyList.value.filter(x => x.historyId !== historyId)
      if (activeHistoryId.value === historyId) {
        newChat()
      }
      ElMessage.success(`删除成功，共删除 ${json.data} 条记录`)
    } else {
      ElMessage.error(json.msg || '删除失败')
    }
  } catch (e) {
    console.error('删除失败:', e)
    ElMessage.error('删除失败')
  }
}

// ========== 退出登录 ==========
async function handleLogout() {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      type: 'warning',
      confirmButtonText: '退出',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  closeCurrentStream()
  clearAuth()
  router.push('/')
  ElMessage.success('已退出登录')
}
</script>

<style scoped>
/* ===== 整体布局 ===== */
.chat-container {
  display: flex;
  height: 100vh;
  overflow: hidden;
  font-family: 'Inter', 'Helvetica Neue', sans-serif;
  color: #1e293b;
  background: #f1f5f9;
}

/* ===== 侧边栏 ===== */
.sidebar {
  width: 280px;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  border-right: 1px solid #e2e8f0;
  flex-shrink: 0;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 16px 10px;
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #3b82f6;
  font-weight: 700;
  font-size: 16px;
}

.new-chat-btn {
  padding: 6px 14px;
}

.sidebar-search {
  padding: 0 16px 12px;
}

.history-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px;
}

.history-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  color: #94a3b8;
  padding: 60px 12px;
  gap: 6px;
}

.history-empty p {
  margin: 8px 0 0;
  font-size: 14px;
  color: #64748b;
}

.history-empty span {
  font-size: 12px;
  color: #cbd5e1;
}

.history-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  margin-bottom: 4px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.15s;
}

.history-item:hover {
  background: #f1f5f9;
}

.history-item.active {
  background: #eff6ff;
  color: #2563eb;
}

.history-icon {
  color: #94a3b8;
  flex-shrink: 0;
}

.history-content {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.history-title {
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.history-time {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 2px;
}

.history-delete {
  color: #cbd5e1;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s, color 0.15s;
  flex-shrink: 0;
}

.history-item:hover .history-delete {
  opacity: 1;
}

.history-delete:hover {
  color: #ef4444;
}

.sidebar-footer {
  padding: 14px 16px;
  border-top: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-avatar {
  background: #3b82f6;
  color: #fff;
  font-weight: 600;
}

.user-name {
  font-weight: 500;
}

.footer-actions {
  display: flex;
  gap: 6px;
}

/* ===== 主区域 ===== */
.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 24px;
  background: #fff;
  border-bottom: 1px solid #e2e8f0;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #1e293b;
  font-weight: 600;
  font-size: 16px;
}

.header-btn {
  border: none;
  background: transparent;
  color: #64748b;
}

.header-btn:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.message-area {
  flex: 1;
  overflow-y: auto;
  padding: 24px 24px 12px;
  background: #f8fafc;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  text-align: center;
  color: #64748b;
}

.empty-icon {
  margin-bottom: 16px;
  color: #cbd5e1;
}

.empty-title {
  margin: 0 0 6px;
  font-size: 24px;
  font-weight: 600;
}

.empty-desc {
  margin-bottom: 24px;
  font-size: 15px;
}

.quick-prompts {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
}

.prompt-chip {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 20px;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
}

.prompt-chip:hover {
  border-color: #3b82f6;
  color: #2563eb;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.15);
}

.message-item {
  display: flex;
  gap: 14px;
  margin-bottom: 20px;
  animation: fadeInUp 0.25s ease;
}

.message-item.user {
  flex-direction: row-reverse;
}

.message-avatar {
  flex-shrink: 0;
}

.ai-avatar {
  background: #10b981;
  color: #fff;
  font-weight: bold;
}

.message-body {
  max-width: 80%;
}

.message-role-name {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 4px;
  padding: 0 4px;
}

.user .message-role-name {
  text-align: right;
}

.message-bubble {
  padding: 12px 16px;
  border-radius: 18px;
  line-height: 1.55;
  font-size: 15px;
  word-break: break-word;
  background: #ffffff;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}

.user .message-bubble {
  background: #3b82f6;
  color: #ffffff;
}

.message-content {
  white-space: pre-wrap;
  text-align: left;
}

.message-content :deep(p) {
  margin: 0 0 10px 0;
}
.message-content :deep(p:last-child) {
  margin-bottom: 0;
}
.message-content :deep(ul),
.message-content :deep(ol) {
  margin-top: 6px;
  margin-bottom: 10px;
  padding-left: 20px;
  text-align: left;
}
.message-content :deep(li) {
  margin-bottom: 4px;
}
.message-content :deep(strong) {
  font-weight: 700;
  color: #0f172a;
}
.user .message-content :deep(strong) {
  color: #fff;
}

.input-area {
  padding: 12px 24px 16px;
  background: #fff;
  border-top: 1px solid #e2e8f0;
}

.input-wrapper {
  max-width: 800px;
  margin: 0 auto;
}

.input-row {
  display: flex;
  align-items: flex-end;
  gap: 10px;
}

.chat-textarea {
  flex: 1;
}

.chat-textarea :deep(textarea) {
  border-radius: 12px;
  padding: 10px 14px;
  line-height: 1.5;
}

.send-btn {
  margin-bottom: 2px;
  width: 42px;
  height: 42px;
}

.input-hint {
  text-align: center;
  font-size: 12px;
  color: #94a3b8;
  margin: 8px 0 0;
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 768px) {
  .sidebar {
    display: none;
  }
}

/* ===== 世界遗产主题覆盖 ===== */
.chat-container {
  background: var(--heritage-bg);
  color: var(--heritage-ink);
  font-family: 'Inter', 'Microsoft YaHei', 'PingFang SC', sans-serif;
}

.sidebar {
  width: 292px;
  background: linear-gradient(180deg, #173f38 0%, #1c4a42 100%);
  border-right: 1px solid rgba(255, 255, 255, 0.08);
  color: #f5efe1;
}

.sidebar-logo {
  color: #e7c873;
}

.sidebar-title {
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  letter-spacing: 0.02em;
}

.new-chat-btn {
  background: #c89b3c;
  border-color: #c89b3c;
  color: #1d2c27;
  font-weight: 600;
}

.new-chat-btn:hover {
  background: #ddb65b;
  border-color: #ddb65b;
  color: #1d2c27;
}

.sidebar-nav {
  padding: 0 16px 12px;
}

.sidebar-nav .el-button + .el-button {
  margin-left: 0;
  margin-top: 8px;
}

.dashboard-btn {
  width: 100%;
  justify-content: center;
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(231, 200, 115, 0.35);
  color: #f3e3b6;
}

.dashboard-btn:hover {
  background: rgba(231, 200, 115, 0.15);
  border-color: #e7c873;
  color: #ffe9ae;
}

.sidebar-search {
  padding: 0 16px 12px;
}

.sidebar-search :deep(.el-input__wrapper) {
  background: rgba(255, 255, 255, 0.08);
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12) inset;
}

.sidebar-search :deep(.el-input__inner) {
  color: #f3ecdc;
}

.sidebar-search :deep(.el-input__inner::placeholder) {
  color: rgba(255, 255, 255, 0.45);
}

.sidebar-search :deep(.el-input__clear) {
  color: rgba(255, 255, 255, 0.55);
}

.history-empty {
  color: rgba(255, 255, 255, 0.45);
}

.history-empty p {
  color: rgba(255, 255, 255, 0.72);
}

.history-empty span {
  color: rgba(255, 255, 255, 0.38);
}

.history-item:hover {
  background: rgba(255, 255, 255, 0.08);
}

.history-item.active {
  background: rgba(200, 155, 60, 0.18);
  color: #f4d98d;
}

.history-icon {
  color: rgba(255, 255, 255, 0.55);
}

.history-item.active .history-icon {
  color: #e7c873;
}

.history-time {
  color: rgba(255, 255, 255, 0.45);
}

.history-delete {
  color: rgba(255, 255, 255, 0.3);
}

.history-delete:hover {
  color: #ff9b89;
}

.sidebar-footer {
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.user-avatar {
  background: #c89b3c;
  color: #1d2c27;
  font-weight: 700;
}

.user-name {
  color: #f5efe1;
}

.footer-actions :deep(.el-button) {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.14);
  color: #f2ead9;
}

.footer-actions :deep(.el-button:hover) {
  background: rgba(255, 255, 255, 0.16);
  border-color: rgba(255, 255, 255, 0.24);
  color: #fff;
}

.main-area {
  background: var(--heritage-bg);
}

.chat-header {
  background: rgba(255, 253, 248, 0.92);
  border-bottom: 1px solid var(--heritage-line);
  backdrop-filter: blur(10px);
}

.header-left {
  color: var(--heritage-ink);
}

.header-icon {
  color: var(--heritage-primary);
}

.header-title {
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  letter-spacing: 0.01em;
}

.header-btn {
  color: var(--heritage-primary);
}

.header-btn:hover {
  background: #e9f1ed;
  color: var(--heritage-primary-dark);
}

.message-area {
  background: linear-gradient(180deg, #fbf8f1 0%, #f4efe4 100%);
}

.empty-icon {
  color: var(--heritage-gold);
}

.empty-title {
  color: var(--heritage-ink);
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
}

.empty-desc {
  color: var(--heritage-muted);
  max-width: 620px;
  line-height: 1.7;
}

.prompt-chip {
  background: var(--heritage-surface);
  border-color: var(--heritage-line);
  color: #4e544e;
}

.prompt-chip:hover {
  border-color: var(--heritage-terracotta);
  color: var(--heritage-terracotta);
  box-shadow: 0 3px 14px rgba(184, 92, 56, 0.14);
}

.ai-avatar {
  background: var(--heritage-primary);
}

.message-role-name {
  color: var(--heritage-muted);
}

.message-bubble {
  background: var(--heritage-surface);
  box-shadow: 0 2px 8px rgba(72, 58, 34, 0.06);
}

.user .message-bubble {
  background: var(--heritage-primary);
}

.message-content :deep(strong) {
  color: var(--heritage-ink);
}

.input-area {
  background: rgba(255, 253, 248, 0.95);
  border-top: 1px solid var(--heritage-line);
}

.input-hint {
  color: #938a79;
}

.chat-textarea :deep(textarea) {
  background: #fffdf8;
}
</style>
