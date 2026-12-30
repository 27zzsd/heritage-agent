<template>
  <section class="heritage-panel timeline-panel">
    <div class="panel-head">
      <div>
        <div class="eyebrow">UNESCO · 1978 — 2026</div>
        <h2>世界遗产列入时间轴</h2>
        <p>柱状为当年列入数量，折线为截至当年的累计数量；点击年份可联动下方地图</p>
      </div>
      <div class="filter-row">
        <el-select
          v-model="filters.country"
          class="filter-select"
          placeholder="全部国家"
          clearable
          filterable
          :disabled="loading"
        >
          <el-option
            v-for="item in countries"
            :key="item.iso"
            :label="`${item.name_zh}（${item.value} 处）`"
            :value="item.iso"
          />
        </el-select>
        <el-select
          v-model="filters.category"
          class="filter-select"
          placeholder="全部类别"
          clearable
          :disabled="loading"
        >
          <el-option
            v-for="item in categories"
            :key="item.code"
            :label="item.name_zh"
            :value="item.code"
          />
        </el-select>
        <el-button :icon="Refresh" :loading="loading" @click="loadTimeline">
          刷新
        </el-button>
      </div>
    </div>

    <div v-if="data.length" class="summary-row">
      <span>当前筛选共 <strong>{{ total }}</strong> 处遗产</span>
      <span>覆盖 <strong>{{ data.length }}</strong> 个年份</span>
      <span v-if="peak.year">峰值年份 <strong>{{ peak.year }}</strong>（{{ peak.value }} 处）</span>
      <span v-if="selectedYear" class="selected-year-chip">
        地图年份 <strong>{{ selectedYear }}</strong> · 再次点击取消
      </span>
    </div>

    <div v-if="error" class="state-panel error-state">
      <el-icon :size="25"><WarningFilled /></el-icon>
      <div>
        <strong>时间轴加载失败</strong>
        <p>{{ error }}</p>
      </div>
      <el-button type="primary" plain size="small" @click="loadTimeline">重试</el-button>
    </div>
    <div v-else-if="loading && !data.length" class="state-panel">
      <el-icon :size="24" class="is-loading"><Loading /></el-icon>
      <span>正在读取 UNESCO 世界遗产数据…</span>
    </div>
    <div v-else-if="!data.length" class="state-panel">
      <el-icon :size="24"><TrendCharts /></el-icon>
      <span>没有符合条件的年度数据，请换一个国家或类别。</span>
    </div>

    <div
      v-show="!error && data.length"
      ref="chartEl"
      class="chart"
      :class="{ 'chart-loading': loading }"
    ></div>

    <p class="source-note">
      数据来源：UNESCO whc001（2026-12-29 快照）。年份为“列入《世界遗产名录》”的年份，不是建造年代；一处跨国遗产仍按一处遗产计数。
    </p>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { Loading, Refresh, TrendCharts, WarningFilled } from '@element-plus/icons-vue'
import {
  fetchHeritageCategories,
  fetchHeritageCountries,
  fetchHeritageTimeline
} from '../api/heritage'

const props = defineProps({
  selectedYear: { type: Number, default: null }
})
const emit = defineEmits(['select-year'])

const filters = reactive({ country: '', category: '' })
const countries = ref([])
const categories = ref([])
const data = ref([])
const loading = ref(false)
const error = ref('')
const chartEl = ref(null)

let chart = null
let requestSeq = 0

const total = computed(() => data.value.reduce((sum, item) => sum + item.value, 0))
const peak = computed(() => {
  return data.value.reduce(
    (best, item) => (item.value > best.value ? item : best),
    { year: '', value: 0 }
  )
})

function disposeChart() {
  if (chart) {
    chart.dispose()
    chart = null
  }
}

function handleResize() {
  chart?.resize()
}

function buildOption() {
  const years = data.value.map((item) => String(item.year))
  const values = data.value.map((item) => item.value)
  const barData = data.value.map((item) =>
    props.selectedYear === item.year
      ? { value: item.value, itemStyle: { color: '#173f38', borderRadius: [4, 4, 0, 0] } }
      : item.value
  )
  let running = 0
  const cumulative = data.value.map((item) => {
    running += item.value
    return running
  })
  const labelInterval = Math.max(0, Math.floor(years.length / 12))

  return {
    animationDuration: 650,
    color: ['#b85c38', '#2f6b5e'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(35, 48, 42, 0.94)',
      borderWidth: 0,
      textStyle: { color: '#fffaf0' },
      formatter(params) {
        const year = params[0]?.axisValue
        const yearly = params.find((item) => item.seriesName === '当年列入')?.value ?? 0
        const accumulated = params.find((item) => item.seriesName === '累计数量')?.value ?? 0
        return `${year} 年<br/>当年列入：<b>${yearly}</b> 处<br/>截至当年累计：<b>${accumulated}</b> 处`
      }
    },
    legend: {
      top: 2,
      right: 10,
      itemWidth: 16,
      itemHeight: 10,
      textStyle: { color: '#6c6a5f', fontSize: 12 }
    },
    grid: { left: 52, right: 62, top: 50, bottom: 68 },
    xAxis: {
      type: 'category',
      data: years,
      axisTick: { alignWithLabel: true },
      axisLine: { lineStyle: { color: '#d9ccb8' } },
      axisLabel: {
        color: '#7b7568',
        fontSize: 11,
        interval: labelInterval,
        rotate: 45
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '当年',
        nameTextStyle: { color: '#8b8272' },
        axisLabel: { color: '#7b7568', fontSize: 11 },
        splitLine: { lineStyle: { color: '#efe5d5' } }
      },
      {
        type: 'value',
        name: '累计',
        nameTextStyle: { color: '#8b8272' },
        axisLabel: { color: '#7b7568', fontSize: 11 },
        splitLine: { show: false }
      }
    ],
    dataZoom: [
      { type: 'inside' },
      {
        type: 'slider',
        height: 16,
        bottom: 16,
        borderColor: 'transparent',
        backgroundColor: '#f1e8d8',
        fillerColor: 'rgba(184, 92, 56, 0.18)',
        handleStyle: { color: '#b85c38' }
      }
    ],
    series: [
      {
        name: '当年列入',
        type: 'bar',
        data: barData,
        barMaxWidth: 16,
        itemStyle: {
          color: '#b85c38',
          borderRadius: [4, 4, 0, 0]
        },
        emphasis: { itemStyle: { color: '#d0784e' } }
      },
      {
        name: '累计数量',
        type: 'line',
        yAxisIndex: 1,
        data: cumulative,
        smooth: true,
        symbol: 'circle',
        symbolSize: 5,
        lineStyle: { width: 2.5, color: '#2f6b5e' },
        itemStyle: { color: '#2f6b5e' }
      }
    ]
  }
}

async function renderChart() {
  await nextTick()
  if (!chartEl.value || !data.value.length) return
  if (!chart) {
    chart = echarts.init(chartEl.value)
    chart.on('click', handleChartClick)
  }
  chart.resize()
  chart.setOption(buildOption(), true)
}

function handleChartClick(params) {
  const year = Number(params?.name ?? params?.axisValue ?? params?.data?.year)
  if (!Number.isInteger(year)) return
  emit('select-year', props.selectedYear === year ? null : year)
}

async function loadTimeline() {
  const current = ++requestSeq
  loading.value = true
  error.value = ''
  try {
    const rows = await fetchHeritageTimeline({
      country: filters.country,
      category: filters.category
    })
    if (current !== requestSeq) return
    data.value = rows.map((item) => ({
      year: Number(item.year),
      value: Number(item.value)
    }))
    await renderChart()
  } catch (err) {
    if (current !== requestSeq) return
    data.value = []
    error.value = err.message || '查询失败，请稍后重试'
    disposeChart()
  } finally {
    if (current === requestSeq) loading.value = false
  }
}

async function loadFilterOptions() {
  const [categoryResult, countryResult] = await Promise.allSettled([
    fetchHeritageCategories(),
    fetchHeritageCountries()
  ])
  if (categoryResult.status === 'fulfilled') {
    categories.value = categoryResult.value
  }
  if (countryResult.status === 'fulfilled') {
    countries.value = countryResult.value
  }
}

watch(
  () => [filters.country, filters.category],
  () => {
    loadTimeline()
  }
)

watch(
  () => props.selectedYear,
  () => {
    renderChart()
  }
)

onMounted(() => {
  window.addEventListener('resize', handleResize)
  loadFilterOptions()
  loadTimeline()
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
  padding: 24px 26px 18px;
  box-shadow: 0 10px 30px rgba(72, 58, 34, 0.06);
}

.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  flex-wrap: wrap;
}

.eyebrow {
  font-size: 11px;
  letter-spacing: 0.18em;
  color: var(--heritage-terracotta);
  font-weight: 700;
  margin-bottom: 7px;
}

.panel-head h2 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 24px;
  color: var(--heritage-ink);
  font-weight: 700;
}

.panel-head p {
  margin: 7px 0 0;
  color: var(--heritage-muted);
  font-size: 13px;
}

.filter-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-select {
  width: 178px;
}

.summary-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 26px;
  margin: 18px 0 4px;
  color: var(--heritage-muted);
  font-size: 13px;
}

.summary-row strong {
  color: var(--heritage-primary-dark);
  font-size: 15px;
}

.selected-year-chip {
  padding: 1px 9px;
  border-radius: 999px;
  background: #eaf2ed;
  color: var(--heritage-primary-dark);
}

.chart {
  width: 100%;
  height: 390px;
  margin-top: 4px;
  transition: opacity 0.2s ease;
}

.chart-loading {
  opacity: 0.55;
}

.state-panel {
  min-height: 190px;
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
  padding: 24px;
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
  font-size: 12px;
  line-height: 1.7;
  color: #968d7b;
}

@media (max-width: 768px) {
  .heritage-panel {
    padding: 18px 16px 14px;
  }
  .chart {
    height: 320px;
  }
  .filter-select {
    width: 150px;
  }
}
</style>
