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
          <div class="hero-kicker">TEMPORAL · SPATIAL · GRAPH</div>
          <h2>在时间与空间中，<br />阅读人类共同的遗产</h2>
          <p>
            图表直接读取后端 Neo4j 统计接口，不经过大模型生成。
            所有数字都来自 UNESCO 官方世界遗产名录的课程项目快照。
          </p>
        </div>
        <div class="hero-chips">
          <div class="hero-chip"><span>时间</span>年度列入趋势</div>
          <div class="hero-chip"><span>类别</span>文化 · 自然 · 双重</div>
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
  align-items: flex-end;
  gap: 28px;
  padding: 30px 34px;
  margin-bottom: 22px;
  border-radius: 22px;
  color: #f8f2e5;
  background:
    radial-gradient(circle at 84% 18%, rgba(200, 155, 60, 0.28), transparent 32%),
    linear-gradient(120deg, #163f38 0%, #22584d 62%, #2f6b5e 100%);
  box-shadow: 0 16px 38px rgba(23, 63, 56, 0.2);
  position: relative;
  overflow: hidden;
}

.dashboard-hero::after {
  content: '';
  position: absolute;
  right: -70px;
  bottom: -120px;
  width: 280px;
  height: 280px;
  border: 1px solid rgba(231, 200, 115, 0.25);
  border-radius: 50%;
}

.hero-copy {
  position: relative;
  z-index: 1;
}

.hero-kicker {
  font-size: 11px;
  letter-spacing: 0.2em;
  color: #e6c575;
  font-weight: 700;
  margin-bottom: 12px;
}

.hero-copy h2 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: clamp(26px, 3.2vw, 38px);
  line-height: 1.28;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.hero-copy p {
  margin: 14px 0 0;
  max-width: 680px;
  color: rgba(248, 242, 229, 0.8);
  font-size: 14px;
  line-height: 1.8;
}

.hero-chips {
  display: flex;
  flex-direction: column;
  gap: 9px;
  position: relative;
  z-index: 1;
  flex-shrink: 0;
}

.hero-chip {
  min-width: 190px;
  padding: 10px 14px;
  border: 1px solid rgba(231, 200, 115, 0.26);
  background: rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  font-size: 13px;
  color: #f6edda;
  backdrop-filter: blur(4px);
}

.hero-chip span {
  display: inline-block;
  min-width: 42px;
  color: #e6c575;
  font-weight: 700;
  font-size: 11px;
  letter-spacing: 0.12em;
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
    padding: 22px 20px;
  }
  .welcome {
    display: none;
  }
}
</style>
