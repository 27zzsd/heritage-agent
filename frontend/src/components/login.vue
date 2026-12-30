<template>
  <div class="login-page">
    <div class="login-shell">
      <section class="login-brand">
        <div class="brand-top">
          <div class="brand-icon">
            <el-icon :size="30"><Compass /></el-icon>
          </div>
          <span class="brand-kicker">UNESCO WORLD HERITAGE</span>
        </div>
        <h1>世界遗产<br />时空图谱智能体</h1>
        <p class="brand-desc">
          从时间、空间与类别中，探索人类共同的遗产。用自然语言查询 UNESCO
          世界遗产名录，看图谱背后的数据。
        </p>
        <div class="brand-tags">
          <span>时间轴</span>
          <span>知识图谱</span>
          <span>智能问答</span>
        </div>
        <div class="brand-orbit" aria-hidden="true">
          <span></span>
          <span></span>
          <span></span>
        </div>
      </section>

      <section class="login-box">
        <div class="login-heading">
          <p class="form-kicker">SIGN IN</p>
          <h2>欢迎回来</h2>
          <p class="form-subtitle">使用已登记的邮箱获取验证码登录</p>
        </div>

        <label class="field-label" for="login-email">邮箱</label>
        <input
          id="login-email"
          v-model="email"
          type="email"
          placeholder="请输入邮箱"
          :disabled="submitting"
          @keyup.enter="sendCode"
        />

        <label class="field-label" for="login-code">验证码</label>
        <div class="code-row">
          <input
            id="login-code"
            v-model="code"
            placeholder="请输入验证码"
            :disabled="submitting"
            @keyup.enter="handleLogin"
          />
          <button
            class="send-btn"
            :disabled="sending || countdown > 0 || !email.trim()"
            @click="sendCode"
          >
            {{ countdown > 0 ? `${countdown}s 后重发` : sending ? '发送中...' : '获取验证码' }}
          </button>
        </div>

        <button class="login-btn" :disabled="submitting" @click="handleLogin">
          {{ submitting ? '登录中...' : '进入智能体' }}
        </button>

        <p class="hint">课程设计演示环境 · 数据来源 UNESCO whc001</p>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { Compass } from '@element-plus/icons-vue'
import { saveAuth } from '../utils/auth'

// ===== 后端地址（FastAPI） =====
const API_BASE = 'http://localhost:8001'

const router = useRouter()

const email = ref('demo@example.com')
const code = ref('')
const sending = ref(false) // 验证码发送中
const submitting = ref(false) // 登录提交中
const countdown = ref(0) // 重发倒计时秒数
let timer = null

// 邮箱格式校验
function isValidEmail(val) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)
}

// 开始倒计时
function startCountdown(seconds = 60) {
  countdown.value = seconds
  clearInterval(timer)
  timer = setInterval(() => {
    countdown.value--
    if (countdown.value <= 0) {
      clearInterval(timer)
      timer = null
      countdown.value = 0
    }
  }, 1000)
}

// 统一解析响应
async function parseJson(res) {
  try {
    return await res.json()
  } catch {
    return { code: res.status, msg: `HTTP ${res.status}`, data: null }
  }
}

// ===== 发送验证码 =====
async function sendCode() {
  const mail = email.value.trim()
  if (!mail) return alert('请输入邮箱')
  if (!isValidEmail(mail)) return alert('邮箱格式不正确')
  if (sending.value || countdown.value > 0) return

  sending.value = true
  try {
    const res = await fetch(
      `${API_BASE}/sendEmail?email=${encodeURIComponent(mail)}`,
      { method: 'GET' }
    )
    const json = await parseJson(res)
    if (json.code === 200) {
      alert('验证码已发送，请查收邮箱')
      startCountdown(60)
    } else {
      alert(json.msg || '发送失败，请稍后重试')
    }
  } catch (e) {
    console.error('发送验证码失败:', e)
    alert('无法连接服务器，请检查后端是否启动')
  } finally {
    sending.value = false
  }
}

// ===== 登录（验证验证码） =====
async function handleLogin() {
  const mail = email.value.trim()
  const c = code.value.trim()

  if (!mail) return alert('请输入邮箱')
  if (!isValidEmail(mail)) return alert('邮箱格式不正确')
  if (!c) return alert('请输入验证码')
  if (submitting.value) return

  submitting.value = true
  try {
    const res = await fetch(`${API_BASE}/checkCode`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: mail, code: c })
    })
    const json = await parseJson(res)

    if (json.code === 200) {
      // 后端返回 { code, msg, data: { access_token, token_type, user_id, username, email } }
      if (!json.data?.access_token) {
        alert('登录响应缺少 access_token，请检查后端是否已升级')
        return
      }
      saveAuth(json.data)
      router.push('/chat')
    } else {
      alert(json.msg || '验证码错误或已过期')
    }
  } catch (e) {
    console.error('登录失败:', e)
    alert('无法连接服务器，请检查后端是否启动')
  } finally {
    submitting.value = false
  }
}

onBeforeUnmount(() => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
})
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px;
  background:
    radial-gradient(circle at 10% 12%, rgba(200, 155, 60, 0.18), transparent 32%),
    radial-gradient(circle at 86% 82%, rgba(47, 107, 94, 0.14), transparent 32%),
    linear-gradient(135deg, #f8f3e8 0%, #efe7d7 100%);
}

.login-shell {
  width: min(920px, 100%);
  min-height: 560px;
  display: grid;
  grid-template-columns: 1.08fr 0.92fr;
  border-radius: 26px;
  overflow: hidden;
  background: var(--heritage-surface);
  box-shadow: 0 28px 70px rgba(55, 45, 28, 0.2);
  border: 1px solid rgba(255, 255, 255, 0.6);
}

.login-brand {
  position: relative;
  overflow: hidden;
  padding: 48px 44px;
  color: #f7f0e1;
  background:
    radial-gradient(circle at 82% 18%, rgba(200, 155, 60, 0.34), transparent 34%),
    linear-gradient(145deg, #153d36 0%, #21554b 62%, #2f6b5e 100%);
}

.brand-top {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 48px;
}

.brand-icon {
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 15px;
  color: #f2d48a;
  border: 1px solid rgba(231, 200, 115, 0.42);
  background: rgba(255, 255, 255, 0.08);
}

.brand-kicker {
  font-size: 11px;
  letter-spacing: 0.18em;
  color: #e7c873;
  font-weight: 700;
}

.login-brand h1 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: clamp(35px, 4vw, 48px);
  line-height: 1.28;
  font-weight: 700;
  letter-spacing: 0.03em;
}

.brand-desc {
  max-width: 390px;
  margin: 22px 0 0;
  color: rgba(247, 240, 225, 0.78);
  font-size: 14px;
  line-height: 1.9;
}

.brand-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  margin-top: 30px;
}

.brand-tags span {
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid rgba(231, 200, 115, 0.32);
  background: rgba(255, 255, 255, 0.07);
  color: #f2e6c4;
  font-size: 12px;
  letter-spacing: 0.06em;
}

.brand-orbit {
  position: absolute;
  right: -82px;
  bottom: -110px;
  width: 310px;
  height: 310px;
  border: 1px solid rgba(231, 200, 115, 0.22);
  border-radius: 50%;
  pointer-events: none;
}

.brand-orbit span {
  position: absolute;
  border: 1px solid rgba(231, 200, 115, 0.16);
  border-radius: 50%;
}

.brand-orbit span:nth-child(1) {
  inset: 32px;
}

.brand-orbit span:nth-child(2) {
  inset: 72px;
}

.brand-orbit span:nth-child(3) {
  top: 34px;
  left: 36px;
  width: 10px;
  height: 10px;
  background: #e7c873;
  border: none;
  box-shadow: 0 0 18px rgba(231, 200, 115, 0.8);
}

.login-box {
  padding: 52px 44px 36px;
  display: flex;
  flex-direction: column;
}

.login-heading {
  margin-bottom: 24px;
}

.form-kicker {
  margin: 0 0 10px;
  color: var(--heritage-terracotta);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.2em;
}

.login-box h2 {
  margin: 0 0 8px;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 27px;
  color: var(--heritage-ink);
}

.form-subtitle {
  margin: 0;
  color: var(--heritage-muted);
  font-size: 13px;
}

.field-label {
  margin: 0 0 7px;
  color: #6a6255;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
}

input {
  padding: 12px 13px;
  font-size: 14px;
  color: var(--heritage-ink);
  background: #fffdf9;
  border: 1px solid #d9cdbb;
  border-radius: 9px;
  outline: none;
  transition: border-color 0.2s, box-shadow 0.2s;
}

input:focus {
  border-color: var(--heritage-primary);
  box-shadow: 0 0 0 3px rgba(47, 107, 94, 0.12);
}

input:disabled {
  background: #f4eee3;
  cursor: not-allowed;
}

.code-row {
  display: flex;
  gap: 10px;
  margin-bottom: 24px;
}

.code-row input {
  flex: 1;
  min-width: 0;
}

.login-box > input {
  margin-bottom: 18px;
}

.send-btn {
  flex-shrink: 0;
  padding: 0 13px;
  font-size: 13px;
  border: 1px solid var(--heritage-primary);
  background: #e9f1ed;
  color: var(--heritage-primary-dark);
  border-radius: 9px;
  cursor: pointer;
  white-space: nowrap;
}

.send-btn:disabled {
  border-color: #d8cebd;
  background: #f4eee3;
  color: #a69f92;
  cursor: not-allowed;
}

.login-btn {
  padding: 12px;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.04em;
  border: none;
  border-radius: 10px;
  background: linear-gradient(120deg, #24564c, #2f6b5e);
  color: #fff;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
  box-shadow: 0 8px 20px rgba(31, 79, 69, 0.22);
}

.login-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 12px 26px rgba(31, 79, 69, 0.28);
}

.login-btn:disabled {
  background: #9ab9b1;
  box-shadow: none;
  cursor: not-allowed;
}

.hint {
  margin: auto 0 0;
  padding-top: 28px;
  text-align: center;
  font-size: 11px;
  line-height: 1.7;
  color: #a09888;
}

@media (max-width: 800px) {
  .login-page {
    padding: 16px;
  }
  .login-shell {
    grid-template-columns: 1fr;
  }
  .login-brand {
    padding: 30px 28px;
  }
  .brand-top {
    margin-bottom: 24px;
  }
  .brand-desc {
    margin-top: 14px;
  }
  .brand-tags {
    margin-top: 18px;
  }
  .login-box {
    padding: 30px 28px;
  }
}
</style>
