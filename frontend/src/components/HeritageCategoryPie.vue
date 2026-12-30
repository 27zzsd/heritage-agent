<template>
  <section class="heritage-panel small-panel">
    <div class="panel-heading">
      <div>
        <div class="eyebrow">CATEGORY</div>
        <h2>遗产类别构成</h2>
        <p>文化遗产、自然遗产与双重遗产的数量分布</p>
      </div>
      <el-icon :size="30" class="panel-icon"><PieChart /></el-icon>
    </div>

    <div v-if="error" class="state-panel error-state">
      <el-icon :size="22"><WarningFilled /></el-icon>
      <div>
        <strong>类别数据加载失败</strong>
        <p>{{ error }}</p>
      </div>
      <el-button type="primary" plain size="small" @click="loadCategories">重试</el-button>
    </div>
    <div v-else-if="loading && !data.length" class="state-panel">
      <el-icon :size="22" class="is-loading"><Loading /></el-icon>
      <span>正在读取类别数据…</span>
    </div>
    <div v-else-if="!data.length" class="state-panel">
      <el-icon :size="22"><PieChart /></el-icon>
      <span>暂无类别数据</span>
    </div>

    <template v-else>
      <div ref="chartEl" class="pie-chart"></div>
      <div class="category-list">
        <div v-for="item in data" :key="item.code" class="category-row">
          <span class="dot" :style="{ background: colorOf(item.code) }"></span>
          <span class="category-name">{{ item.name_zh }}</span>
          <strong>{{ item.value }}<small> 处</small></strong>
          <span class="percent">{{ percentOf(item.value) }}%</span>
        </div>
      </div>
      <p class="source-note">共 {{ total }} 处遗产；数据来自 <code>/heritage/categories</code>。</p>
    </template>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { Loading, PieChart, WarningFilled } from '@element-plus/icons-vue'
import { fetchHeritageCategories } from '../api/heritage'

const data = ref([])
const loading = ref(false)
const error = ref('')
const chartEl = ref(null)
let chart = null

const total = computed(() => data.value.reduce((sum, item) => sum + item.value, 0))

function colorOf(code) {
  return { Cultural: '#b85c38', Natural: '#2f6b5e', Mixed: '#c89b3c' }[code] || '#8a7a63'
}

function percentOf(value) {
  if (!total.value) return '0.0'
  return ((value / total.value) * 100).toFixed(1)
}

function disposeChart() {
  if (chart) {
    chart.dispose()
    chart = null
  }
}

function handleResize() {
  chart?.resize()
}

function renderChart() {
  if (!chartEl.value || !data.value.length) return
  if (!chart) chart = echarts.init(chartEl.value)
  chart.setOption(
    {
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(35, 48, 42, 0.94)',
        borderWidth: 0,
        textStyle: { color: '#fffaf0' },
        formatter: '{b}<br/><b>{c}</b> 处（{d}%）'
      },
      series: [
        {
          type: 'pie',
          radius: ['52%', '78%'],
          center: ['50%', '50%'],
          avoidLabelOverlap: true,
          padAngle: 2,
          itemStyle: {
            borderRadius: 8,
            borderColor: '#fffdf8',
            borderWidth: 2
          },
          label: { show: false },
          labelLine: { show: false },
          emphasis: {
            scale: true,
            scaleSize: 5,
            label: { show: false }
          },
          data: data.value.map((item) => ({
            name: item.name_zh,
            value: item.value,
            itemStyle: { color: colorOf(item.code) }
          }))
        }
      ]
    },
    true
  )
}

async function loadCategories() {
  loading.value = true
  error.value = ''
  try {
    data.value = await fetchHeritageCategories()
    await nextTick()
    renderChart()
  } catch (err) {
    data.value = []
    error.value = err.message || '查询失败'
    disposeChart()
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  window.addEventListener('resize', handleResize)
  loadCategories()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  disposeChart()
})
</script>

<style scoped>
.heritage-panel {
  background: var(--heritage-surface);
  border: 1px solid var(--heritage-line);
  border-radius: 20px;
  padding: 22px 24px 18px;
  box-shadow: 0 10px 30px rgba(72, 58, 34, 0.06);
}
.panel-heading {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}
.eyebrow {
  font-size: 11px;
  letter-spacing: 0.18em;
  color: var(--heritage-terracotta);
  font-weight: 700;
  margin-bottom: 6px;
}
.panel-heading h2 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 21px;
  color: var(--heritage-ink);
}
.panel-heading p {
  margin: 6px 0 0;
  color: var(--heritage-muted);
  font-size: 13px;
}
.panel-icon {
  color: var(--heritage-gold);
  flex-shrink: 0;
}
.pie-chart {
  width: 100%;
  height: 238px;
  margin-top: 8px;
}
.category-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 2px;
}
.category-row {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 13px;
  color: #4f564f;
  padding: 6px 10px;
  border-radius: 9px;
  background: #faf6ee;
}
.dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}
.category-name {
  flex: 1;
}
.category-row strong {
  color: var(--heritage-ink);
  font-size: 15px;
}
.category-row small {
  font-weight: 400;
  color: var(--heritage-muted);
  font-size: 11px;
}
.percent {
  width: 48px;
  text-align: right;
  color: var(--heritage-muted);
  font-size: 12px;
}
.state-panel {
  min-height: 260px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--heritage-muted);
  font-size: 14px;
  background: #faf6ed;
  border-radius: 14px;
  margin-top: 14px;
}
.error-state {
  justify-content: flex-start;
  padding: 22px;
  color: #9b3d2e;
  background: #fbf0eb;
}
.error-state strong {
  display: block;
  margin-bottom: 4px;
}
.error-state p {
  margin: 0;
  color: #8e635b;
  font-size: 13px;
}
.error-state .el-button {
  margin-left: auto;
}
.source-note {
  margin: 14px 0 0;
  color: #968d7b;
  font-size: 12px;
  line-height: 1.6;
}
.source-note code {
  color: #7e6a50;
  background: #f3ecde;
  padding: 1px 5px;
  border-radius: 4px;
}
</style>
