<template>
  <div class="dashboard-page">
    <header class="dashboard-header">
      <div class="brand">
        <div class="brand-mark">
          <el-icon :size="25"><Compass /></el-icon>
        </div>
        <div>
          <div class="brand-kicker">UNESCO WORLD HERITAGE</div>
          <h1>世界遗产时空图谱</h1>
        </div>
      </div>
      <div class="header-actions">
        <span class="welcome">你好，{{ username }}</span>
        <el-button :icon="Back" @click="router.push('/chat')">返回对话</el-button>
        <el-tooltip content="退出登录" placement="bottom">
          <el-button :icon="SwitchButton" circle @click="handleLogout" />
        </el-tooltip>
      </div>
    </header>

    <main class="dashboard-content">
      <section class="dashboard-hero">
        <div class="hero-copy">
          <h2>
            以时间为轴<br />
            以空间为卷<br />
            <span>读懂人类共同的遗产</span>
          </h2>
        </div>
        <div class="hero-chips">
          <div class="hero-chip"><span>时间</span>年度列入趋势</div>
          <div class="hero-chip"><span>类别</span>文化 自然 双重</div>
          <div class="hero-chip"><span>国家</span>拥有量排行</div>
        </div>
      </section>

      <HeritageTimeline :selected-year="selectedYear" @select-year="handleYearSelect" />

      <HeritageMapScatter
        :selected-year="selectedYear"
        class="dashboard-map"
        @clear-year="handleYearSelect(null)"
      />

      <div class="chart-grid">
        <HeritageCategoryPie />
        <HeritageCountryRanking />
      </div>

      <footer class="dashboard-footer">
        <span>数据来源：UNESCO whc001（2026-12-29 快照），许可 CC BY-SA 4.0</span>
        <span>课程设计演示 · 世界遗产时空图谱智能体</span>
      </footer>
    </main>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Back, Compass, SwitchButton } from '@element-plus/icons-vue'
import HeritageTimeline from './HeritageTimeline.vue'
import HeritageMapScatter from './HeritageMapScatter.vue'
import HeritageCategoryPie from './HeritageCategoryPie.vue'
import HeritageCountryRanking from './HeritageCountryRanking.vue'
import { clearAuth, getUsername } from '../utils/auth'

const router = useRouter()
const route = useRoute()
const username = ref(getUsername() || '游客')

function parseYear(value) {
  if (value === undefined || value === null || value === '') return null
  const year = Number(value)
  return Number.isInteger(year) && year >= 1000 && year <= 2100 ? year : null
}

const selectedYear = ref(parseYear(route.query.year))

function handleYearSelect(year) {
  const next = year === null || year === undefined || year === '' ? null : Number(year)
  selectedYear.value = Number.isInteger(next) ? next : null
  const query = { ...route.query }
  if (selectedYear.value === null) {
    delete query.year
  } else {
    query.year = String(selectedYear.value)
  }
  router.replace({ query })
}

watch(
  () => route.query.year,
  (value) => {
    selectedYear.value = parseYear(value)
  }
)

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
  clearAuth()
  router.push('/')
  ElMessage.success('已退出登录')
}
</script>

<style scoped>
.dashboard-page {
  min-height: 100vh;
  background:
    radial-gradient(circle at 10% 0%, rgba(200, 155, 60, 0.12), transparent 30%),
    radial-gradient(circle at 92% 18%, rgba(47, 107, 94, 0.1), transparent 28%),
    var(--heritage-bg);
  color: var(--heritage-ink);
}

.dashboard-header {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  padding: 13px 32px;
  background: rgba(255, 253, 248, 0.9);
  border-bottom: 1px solid var(--heritage-line);
  backdrop-filter: blur(14px);
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-mark {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 14px;
  color: #f4d78b;
  background: linear-gradient(145deg, #173f38, #2f6b5e);
  box-shadow: 0 6px 16px rgba(23, 63, 56, 0.22);
}

.brand-kicker {
  font-size: 10px;
  letter-spacing: 0.17em;
  color: var(--heritage-terracotta);
  font-weight: 700;
  margin-bottom: 1px;
}

.brand h1 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 21px;
  font-weight: 700;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.welcome {
  font-size: 13px;
  color: var(--heritage-muted);
  margin-right: 4px;
}

.dashboard-content {
  width: min(1360px, 100%);
  margin: 0 auto;
  padding: 26px 26px 30px;
  box-sizing: border-box;
}

.dashboard-hero {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 40px;
  min-height: 238px;
  padding: 36px 46px;
  margin-bottom: 24px;
  border-radius: 24px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  color: #f8f2e5;
  background:
    radial-gradient(circle at 86% 8%, rgba(230, 197, 117, 0.3), transparent 30%),
    radial-gradient(circle at 6% 112%, rgba(255, 255, 255, 0.12), transparent 38%),
    linear-gradient(118deg, #10362f 0%, #1c4b42 52%, #2f6d5f 100%);
  box-shadow: 0 22px 48px rgba(23, 63, 56, 0.22);
  position: relative;
  overflow: hidden;
}

.dashboard-hero::before {
  content: '';
  position: absolute;
  left: -130px;
  top: -170px;
  width: 430px;
  height: 430px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 50%;
  box-shadow:
    0 0 0 46px rgba(255, 255, 255, 0.035),
    0 0 0 96px rgba(255, 255, 255, 0.025);
  pointer-events: none;
}

.dashboard-hero::after {
  content: '';
  position: absolute;
  right: -74px;
  bottom: -146px;
  width: 320px;
  height: 320px;
  border: 1px solid rgba(231, 200, 115, 0.28);
  border-radius: 50%;
  box-shadow: 0 0 0 30px rgba(231, 200, 115, 0.05);
  pointer-events: none;
}

.hero-copy {
  position: relative;
  z-index: 1;
  padding-left: 26px;
}

.hero-copy::before {
  content: '';
  position: absolute;
  left: 0;
  top: 6px;
  bottom: 6px;
  width: 3px;
  border-radius: 3px;
  background: linear-gradient(180deg, #f0d58a, rgba(240, 213, 138, 0.1));
}

.hero-copy h2 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'STSong', 'SimSun', serif;
  font-size: clamp(32px, 4vw, 50px);
  line-height: 1.22;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: #fbf5e8;
  text-shadow: 0 8px 26px rgba(5, 25, 22, 0.28);
}

.hero-copy h2 span {
  display: inline-block;
  margin-top: 12px;
  font-size: 0.56em;
  line-height: 1.3;
  font-weight: 500;
  letter-spacing: 0.16em;
  color: #e6c575;
}

.hero-chips {
  display: flex;
  flex-direction: column;
  gap: 10px;
  position: relative;
  z-index: 1;
  flex-shrink: 0;
}

.hero-chip {
  min-width: 228px;
  padding: 11px 16px;
  border: 1px solid rgba(231, 200, 115, 0.22);
  background: rgba(7, 30, 26, 0.22);
  border-radius: 10px;
  font-size: 13px;
  letter-spacing: 0.04em;
  color: #f6edda;
  backdrop-filter: blur(8px);
}

.hero-chip span {
  display: inline-block;
  min-width: 46px;
  margin-right: 12px;
  padding-right: 12px;
  border-right: 1px solid rgba(231, 200, 115, 0.32);
  color: #e6c575;
  font-weight: 700;
  font-size: 11px;
  letter-spacing: 0.16em;
}

.chart-grid {
  display: grid;
  grid-template-columns: 1fr 1.12fr;
  gap: 22px;
  margin-top: 22px;
}

.dashboard-map {
  display: block;
  margin-top: 22px;
}

.dashboard-footer {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-top: 22px;
  padding: 16px 4px 0;
  border-top: 1px solid var(--heritage-line);
  color: #938a79;
  font-size: 12px;
}

@media (max-width: 980px) {
  .dashboard-hero {
    align-items: flex-start;
    flex-direction: column;
    gap: 26px;
    padding: 30px 30px;
  }
  .hero-chips {
    flex-direction: row;
    flex-wrap: wrap;
  }
  .hero-chip {
    min-width: 150px;
  }
  .chart-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 700px) {
  .dashboard-header {
    padding: 12px 16px;
    align-items: flex-start;
    flex-direction: column;
  }
  .dashboard-content {
    padding: 16px 12px 24px;
  }
  .dashboard-hero {
    padding: 26px 22px;
  }
  .hero-copy {
    padding-left: 18px;
  }
  .hero-copy h2 {
    font-size: clamp(28px, 8vw, 38px);
  }
  .welcome {
    display: none;
  }
}
</style>
