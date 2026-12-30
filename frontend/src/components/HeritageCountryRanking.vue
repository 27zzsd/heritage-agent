<template>
  <section class="heritage-panel small-panel">
    <div class="panel-heading">
      <div>
        <div class="eyebrow">COUNTRIES</div>
        <h2>国家拥有量排行</h2>
        <p>按世界遗产所在国家统计，展示前 10 名</p>
      </div>
      <el-icon :size="30" class="panel-icon"><Histogram /></el-icon>
    </div>

    <div v-if="error" class="state-panel error-state">
      <el-icon :size="22"><WarningFilled /></el-icon>
      <div>
        <strong>国家排行加载失败</strong>
        <p>{{ error }}</p>
      </div>
      <el-button type="primary" plain size="small" @click="loadCountries">重试</el-button>
    </div>
    <div v-else-if="loading && !data.length" class="state-panel">
      <el-icon :size="22" class="is-loading"><Loading /></el-icon>
      <span>正在读取国家数据…</span>
    </div>
    <div v-else-if="!data.length" class="state-panel">
      <el-icon :size="22"><Histogram /></el-icon>
      <span>暂无国家数据</span>
    </div>
    <template v-else>
      <div ref="chartEl" class="ranking-chart"></div>
      <p class="source-note">
        共 {{ data.length }} 个国家/地区；Top10 榜首为 {{ top10[0]?.name_zh }}（{{ top10[0]?.value }} 处）。
        跨国遗产会在多个国家各计一次，因此各国数量合计可能大于遗产总数。
      </p>
    </template>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { Histogram, Loading, WarningFilled } from '@element-plus/icons-vue'
import { fetchHeritageCountries } from '../api/heritage'

const data = ref([])
const loading = ref(false)
const error = ref('')
const chartEl = ref(null)
let chart = null

const top10 = computed(() => data.value.slice(0, 10))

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
  if (!chartEl.value || !top10.value.length) return
  if (!chart) chart = echarts.init(chartEl.value)
  const rows = top10.value
  chart.setOption(
    {
      animationDuration: 650,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: 'rgba(35, 48, 42, 0.94)',
        borderWidth: 0,
        textStyle: { color: '#fffaf0' },
        formatter(params) {
          const item = rows[params[0].dataIndex]
          return `${item.iso} · ${item.name_zh}<br/>世界遗产：<b>${item.value}</b> 处`
        }
      },
      grid: { left: 82, right: 40, top: 10, bottom: 8 },
      xAxis: {
        type: 'value',
        axisLabel: { color: '#8b8272', fontSize: 11 },
        splitLine: { lineStyle: { color: '#efe5d5' } }
      },
      yAxis: {
        type: 'category',
        inverse: true,
        data: rows.map((item) => item.name_zh),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: '#d9ccb8' } },
        axisLabel: {
          color: '#5f5a4f',
          fontSize: 12,
          width: 74,
          overflow: 'truncate'
        }
      },
      series: [
        {
          type: 'bar',
          data: rows.map((item) => item.value),
          barMaxWidth: 17,
          itemStyle: {
            borderRadius: [0, 4, 4, 0],
            color: (params) => (params.dataIndex < 3 ? '#c89b3c' : '#2f6b5e')
          },
          label: {
            show: true,
            position: 'right',
            color: '#5f5a4f',
            fontSize: 11
          }
        }
      ]
    },
    true
  )
}

async function loadCountries() {
  loading.value = true
  error.value = ''
  try {
    data.value = await fetchHeritageCountries()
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
  loadCountries()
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
.ranking-chart {
  width: 100%;
  height: 320px;
  margin-top: 10px;
}
.state-panel {
  min-height: 300px;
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
  margin: 8px 0 0;
  color: #968d7b;
  font-size: 12px;
  line-height: 1.65;
}
</style>
