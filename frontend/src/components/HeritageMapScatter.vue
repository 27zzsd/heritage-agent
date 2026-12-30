<template>
  <section ref="sectionEl" class="heritage-panel map-panel" data-testid="map-panel">
    <div class="panel-head">
      <div>
        <div class="eyebrow">时空分布</div>
        <h2>世界遗产全球分布</h2>
        <p>点击标记查看详情；在上方时间轴点选年份可联动筛选。</p>
      </div>
      <div class="map-summary" data-testid="map-summary">
        <span v-if="selectedYear" class="window-pill">{{ yearLabel }}</span>
        <span>共 <strong>{{ totalCount }}</strong> 处</span>
        <span>地图 <strong>{{ points.length }}</strong> 处</span>
        <span v-if="geoMissing > 0" class="missing-geo">缺坐标 {{ geoMissing }} 处</span>
      </div>
    </div>

    <div v-if="hasAnswerContext" class="answer-context" data-testid="map-answer-context">
      <div class="context-head">
        <div>
          <span class="context-kicker">来自回答</span>
          <strong>{{ focusIds.length ? `定位 ${focusIds.length} 处遗产` : '按回答条件定位' }}</strong>
        </div>
        <div class="context-actions">
          <el-button v-if="traceId" size="small" type="primary" plain @click="openTrace">
            查看数据链
          </el-button>
          <el-button size="small" text @click="clearAnswerContext">清除定位</el-button>
        </div>
      </div>
      <div v-if="focusIds.length" class="focus-list">
        <button
          v-for="item in focusPreview"
          :key="item.id"
          type="button"
          class="focus-chip"
          @click="focusOnPoint(item)"
        >
          {{ item.name }} <small>#{{ item.id }}</small>
        </button>
        <span v-if="missingFocusCount" class="focus-missing">
          {{ missingFocusCount }} 处引用节点未在当前范围或缺少坐标
        </span>
      </div>
    </div>

    <div class="map-toolbar">
      <div class="year-mode">
        <span class="toolbar-label">年份口径</span>
        <el-radio-group v-model="yearMode" size="small" :disabled="!selectedYear">
          <el-radio-button value="cumulative">截至该年</el-radio-button>
          <el-radio-button value="year">仅当年</el-radio-button>
        </el-radio-group>
        <el-button v-if="selectedYear" text size="small" @click="$emit('clear-year')">
          全部年份
        </el-button>
        <span v-else class="toolbar-hint">在上方时间轴点选年份</span>
      </div>
      <div class="map-filters">
        <el-select
          v-model="filters.category"
          size="small"
          placeholder="全部类别"
          clearable
          aria-label="遗产类别"
        >
          <el-option
            v-for="(meta, code) in CATEGORY_META"
            :key="code"
            :label="meta.label"
            :value="code"
          />
        </el-select>
        <el-select
          v-model="filters.country"
          size="small"
          placeholder="全部国家"
          clearable
          filterable
          aria-label="所在国家"
        >
          <el-option
            v-for="item in countries"
            :key="item.iso"
            :label="item.name_zh || item.name_en"
            :value="item.iso"
          />
        </el-select>
      </div>
    </div>

    <div v-if="error" class="state-panel error-state">
      <el-icon :size="22"><WarningFilled /></el-icon>
      <div>
        <strong>地图数据加载失败</strong>
        <p>{{ error }}</p>
      </div>
      <el-button type="primary" plain size="small" @click="loadMapData">重试</el-button>
    </div>
    <div v-else-if="loading && !points.length" class="state-panel">
      <el-icon :size="22" class="is-loading"><Loading /></el-icon>
      <span>正在读取经纬度数据…</span>
    </div>
    <div v-else-if="!points.length" class="state-panel">
      <el-icon :size="22"><MapLocation /></el-icon>
      <span>当前筛选下没有带坐标的遗产</span>
    </div>

    <div
      v-show="!error && points.length"
      ref="chartEl"
      class="world-chart"
      :class="{ 'chart-loading': loading }"
    ></div>

    <div v-if="selectedPoint" class="point-detail" data-testid="map-point-detail">
      <div class="point-info">
        <div class="point-title">
          <strong>{{ selectedDetail?.display_name || selectedPoint.name }}</strong>
          <span>#{{ selectedPoint.id }}</span>
        </div>
        <p>
          {{ selectedPoint.year }} 年列入 · {{ categoryLabel(selectedPoint.category) }}
          <template v-if="selectedDetail?.countries_text"> · {{ selectedDetail.countries_text }}</template>
          <template v-if="selectedDetail?.criteria_codes?.length">
            · {{ selectedDetail.criteria_codes.map((item) => `(${item})`).join(' ') }}
          </template>
          <span v-if="selectedLoading" class="loading-text">· 正在读取详情…</span>
        </p>
      </div>
      <div class="point-actions">
        <el-button size="small" type="primary" plain @click="openHeritage(selectedPoint.id)">
          查看图谱关系
        </el-button>
        <el-button size="small" text @click="closeSelectedPoint">关闭</el-button>
      </div>
    </div>

    <p class="source-note">
      底图：Natural Earth / world-atlas；坐标为平均代表点，缺坐标的遗产不显示。
    </p>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { feature } from 'topojson-client'
import worldTopo from 'world-atlas/countries-110m.json'
import { Loading, MapLocation, WarningFilled } from '@element-plus/icons-vue'
import {
  fetchHeritageCountries,
  fetchHeritageMap,
  fetchHeritageTimeline
} from '../api/heritage'
import { getHeritageDetail } from '../api/data'

const props = defineProps({
  selectedYear: { type: Number, default: null }
})
const emit = defineEmits(['clear-year'])

const MAP_NAME = 'heritage-world'
const CATEGORY_META = {
  Cultural: { label: '文化遗产', color: '#b85c38' },
  Natural: { label: '自然遗产', color: '#2f6b5e' },
  Mixed: { label: '文化与自然双重遗产', color: '#c89b3c' }
}
const CATEGORY_ALIASES = {
  cultural: 'Cultural',
  culture: 'Cultural',
  '文化遗产': 'Cultural',
  '文化': 'Cultural',
  natural: 'Natural',
  nature: 'Natural',
  '自然遗产': 'Natural',
  '自然': 'Natural',
  mixed: 'Mixed',
  '文化与自然双重遗产': 'Mixed',
  '文化和自然双重遗产': 'Mixed',
  '文化自然双重遗产': 'Mixed',
  '双重遗产': 'Mixed'
}

const route = useRoute()
const router = useRouter()
const filters = reactive({
  country: String(route.query.country || '').trim(),
  category: normalizeCategory(route.query.category)
})
const yearMode = ref(route.query.mode === 'year' ? 'year' : 'cumulative')
const countries = ref([])
const points = ref([])
const totalCount = ref(0)
const loading = ref(false)
const error = ref('')
const chartEl = ref(null)
const sectionEl = ref(null)
const selectedPoint = ref(null)
const selectedDetail = ref(null)
const selectedLoading = ref(false)

let chart = null
let mapRegistered = false
let requestSeq = 0
let readyToWatch = false
let detailSeq = 0

const focusIds = computed(() => {
  const raw = String(route.query.focus || '')
  return [...new Set(raw.split(',').map((item) => item.trim()).filter(Boolean))]
})
const traceId = computed(() => String(route.query.trace || '').trim())
const focusSet = computed(() => new Set(focusIds.value))
const pointMap = computed(() => {
  const map = new Map()
  for (const item of points.value) map.set(String(item.id), item)
  return map
})
const focusPoints = computed(() =>
  focusIds.value.map((id) => pointMap.value.get(id)).filter(Boolean)
)
const focusPreview = computed(() => focusPoints.value.slice(0, 10))
const missingFocusCount = computed(() => focusIds.value.length - focusPoints.value.length)
const hasAnswerContext = computed(() => focusIds.value.length > 0 || !!traceId.value)
const geoMissing = computed(() => Math.max((totalCount.value || 0) - points.value.length, 0))
const yearLabel = computed(() => {
  if (!props.selectedYear) return ''
  return yearMode.value === 'year'
    ? `${props.selectedYear} 年当年`
    : `截至 ${props.selectedYear} 年`
})

function normalizeCategory(value) {
  if (!value) return ''
  const text = String(value).trim()
  if (CATEGORY_META[text]) return text
  return CATEGORY_ALIASES[text] || CATEGORY_ALIASES[text.toLowerCase()] || ''
}

function categoryLabel(code) {
  return CATEGORY_META[code]?.label || code || '未分类'
}

function resolveCountry(value) {
  if (!value) return ''
  const raw = String(value).trim()
  if (!raw) return ''
  const lower = raw.toLowerCase()
  const matched = countries.value.find(
    (item) =>
      String(item.iso || '').toLowerCase() === lower ||
      String(item.name_zh || '').toLowerCase() === lower ||
      String(item.name_en || '').toLowerCase() === lower
  )
  return matched ? matched.iso : raw
}

function ensureMap() {
  if (mapRegistered) return
  const geoJson = feature(worldTopo, worldTopo.objects.countries)
  echarts.registerMap(MAP_NAME, geoJson)
  mapRegistered = true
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

function buildParams() {
  const params = {}
  if (filters.country) params.country = filters.country
  if (filters.category) params.category = filters.category
  if (props.selectedYear) {
    if (yearMode.value === 'year') {
      params.start_year = props.selectedYear
      params.end_year = props.selectedYear
    } else {
      params.end_year = props.selectedYear
    }
  }
  return params
}

function geoViewFor(focusPoints) {
  if (!focusPoints.length) return { center: [8, 16], zoom: 1.18 }
  const lngs = focusPoints.map((item) => Number(item.lng))
  const lats = focusPoints.map((item) => Number(item.lat))
  const minLng = Math.min(...lngs)
  const maxLng = Math.max(...lngs)
  const minLat = Math.min(...lats)
  const maxLat = Math.max(...lats)
  const center = [(minLng + maxLng) / 2, (minLat + maxLat) / 2]
  if (focusPoints.length === 1) return { center, zoom: 5.6 }
  const span = Math.max(maxLng - minLng, (maxLat - minLat) * 1.7, 8)
  return { center, zoom: Math.max(1.35, Math.min(6, 300 / span)) }
}

function pointData(item, meta, focused, hasFocus) {
  const base = {
    name: item.name,
    value: [item.lng, item.lat],
    year: item.year,
    id: item.id,
    category: item.category
  }
  if (!hasFocus) {
    return {
      ...base,
      symbolSize: 5,
      itemStyle: {
        color: meta.color,
        opacity: 0.72,
        borderColor: '#fffdf8',
        borderWidth: 0.35
      }
    }
  }
  if (focused) {
    return {
      ...base,
      symbolSize: 8,
      itemStyle: {
        color: meta.color,
        opacity: 1,
        borderColor: '#173f38',
        borderWidth: 1.3,
        shadowBlur: 9,
        shadowColor: 'rgba(23, 63, 56, 0.35)'
      },
      label: focusIds.value.length === 1
        ? {
            show: true,
            position: 'right',
            formatter: item.name,
            color: '#173f38',
            fontSize: 12,
            fontWeight: 600,
            textBorderColor: '#fffdf8',
            textBorderWidth: 2
          }
        : undefined
    }
  }
  return {
    ...base,
    symbolSize: 4,
    itemStyle: {
      color: meta.color,
      opacity: 0.13,
      borderColor: '#fffdf8',
      borderWidth: 0.2
    }
  }
}

function renderChart() {
  if (!chartEl.value || !points.value.length) return
  ensureMap()
  if (!chart) {
    chart = echarts.init(chartEl.value)
    chart.on('click', handleChartClick)
  }

  const hasFocus = focusSet.value.size > 0
  const visibleFocus = focusPoints.value
  const series = Object.entries(CATEGORY_META).map(([code, meta]) => ({
    name: meta.label,
    type: 'scatter',
    coordinateSystem: 'geo',
    data: points.value
      .filter((item) => item.category === code)
      .map((item) =>
        pointData(item, meta, hasFocus && focusSet.value.has(String(item.id)), hasFocus)
      ),
    emphasis: {
      scale: 1.7,
      itemStyle: { opacity: 1, borderColor: '#173f38', borderWidth: 1 }
    }
  }))

  if (hasFocus && visibleFocus.length) {
    series.push({
      name: '本次回答涉及',
      type: 'effectScatter',
      coordinateSystem: 'geo',
      data: visibleFocus.map((item) => ({
        name: item.name,
        value: [item.lng, item.lat],
        year: item.year,
        id: item.id,
        category: item.category
      })),
      symbolSize: 10,
      showEffectOn: 'render',
      rippleEffect: { brushType: 'stroke', scale: 3.6, period: 3.2 },
      itemStyle: {
        color: '#173f38',
        opacity: 0.65,
        borderColor: '#fffdf8',
        borderWidth: 1
      },
      zlevel: 3
    })
  }

  const view = geoViewFor(visibleFocus)
  chart.setOption(
    {
      animationDuration: 600,
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(35, 48, 42, 0.94)',
        borderWidth: 0,
        textStyle: { color: '#fffaf0' },
        formatter(params) {
          const item = params.data || {}
          const meta = CATEGORY_META[item.category] || {}
          return `${item.name}<br/>${meta.label || ''} · ${item.year} 年列入<br/>编号 ${item.id}`
        }
      },
      legend: {
        top: 2,
        right: 8,
        itemWidth: 12,
        itemHeight: 12,
        textStyle: { color: '#6c6a5f', fontSize: 12 },
        data: Object.values(CATEGORY_META).map((item) => item.label)
      },
      geo: {
        map: MAP_NAME,
        roam: true,
        zoom: view.zoom,
        center: view.center,
        silent: true,
        itemStyle: {
          areaColor: '#e8eee8',
          borderColor: '#cfc3ad',
          borderWidth: 0.55
        },
        emphasis: { disabled: true },
        select: { disabled: true }
      },
      series
    },
    true
  )
}

function handleChartClick(params) {
  const id = params?.data?.id
  if (id === undefined || id === null) return
  const point = pointMap.value.get(String(id))
  if (point) selectPoint(point, false)
}

function selectPoint(point, center = false) {
  selectedPoint.value = point
  loadPointDetail(point.id)
  if (center && chart) {
    chart.setOption({ geo: { center: [point.lng, point.lat], zoom: 5.6 } })
  }
}

function focusOnPoint(point) {
  selectPoint(point, true)
}

function closeSelectedPoint() {
  selectedPoint.value = null
  selectedDetail.value = null
  detailSeq += 1
}

async function loadPointDetail(id) {
  const current = ++detailSeq
  selectedLoading.value = true
  selectedDetail.value = null
  try {
    const detail = await getHeritageDetail(String(id))
    if (current === detailSeq) selectedDetail.value = detail
  } catch {
    if (current === detailSeq) selectedDetail.value = null
  } finally {
    if (current === detailSeq) selectedLoading.value = false
  }
}

function openHeritage(id) {
  router.push({ path: '/data', query: { heritage: String(id) } })
}

function openTrace() {
  if (traceId.value) router.push({ path: '/data', query: { trace: traceId.value } })
}

function clearAnswerContext() {
  const query = { ...route.query }
  delete query.focus
  delete query.trace
  router.replace({ query })
}

async function loadMapData() {
  const current = ++requestSeq
  loading.value = true
  error.value = ''
  closeSelectedPoint()
  try {
    const params = buildParams()
    const [mapResult, timelineResult] = await Promise.allSettled([
      fetchHeritageMap(params),
      fetchHeritageTimeline(params)
    ])
    if (current !== requestSeq) return
    if (mapResult.status !== 'fulfilled') {
      throw mapResult.reason || new Error('地图数据加载失败')
    }
    points.value = Array.isArray(mapResult.value) ? mapResult.value : []
    totalCount.value =
      timelineResult.status === 'fulfilled'
        ? timelineResult.value.reduce((sum, item) => sum + Number(item.value || 0), 0)
        : points.value.length
    await nextTick()
    renderChart()
  } catch (err) {
    if (current !== requestSeq) return
    points.value = []
    totalCount.value = 0
    error.value = err.message || '查询失败'
    disposeChart()
  } finally {
    if (current === requestSeq) loading.value = false
  }
}

async function loadCountryOptions() {
  try {
    countries.value = await fetchHeritageCountries()
  } catch {
    countries.value = []
  }
}

watch(
  () => [filters.category, filters.country, props.selectedYear, yearMode.value],
  () => {
    if (readyToWatch) loadMapData()
  }
)

watch(
  () => focusIds.value.join(','),
  () => {
    if (points.value.length) renderChart()
  }
)

onMounted(async () => {
  window.addEventListener('resize', handleResize)
  await loadCountryOptions()
  filters.country = resolveCountry(filters.country)
  readyToWatch = true
  await loadMapData()
  if (hasAnswerContext.value) {
    await nextTick()
    sectionEl.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  disposeChart()
  detailSeq += 1
})
</script>

<style scoped>
.heritage-panel {
  background: var(--heritage-surface);
  border: 1px solid var(--heritage-line);
  border-radius: 20px;
  padding: 22px 24px 18px;
  box-shadow: 0 10px 30px rgba(72, 58, 34, 0.06);
  scroll-margin-top: 86px;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 18px;
  flex-wrap: wrap;
}
.eyebrow {
  margin-bottom: 6px;
  color: var(--heritage-terracotta);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
}
.panel-head h2 {
  margin: 0;
  color: var(--heritage-ink);
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 23px;
}
.panel-head p {
  margin: 6px 0 0;
  color: var(--heritage-muted);
  font-size: 13px;
}
.map-summary {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 7px;
  align-items: center;
}
.map-summary > span {
  padding: 5px 10px;
  border-radius: 999px;
  background: #edf3ef;
  color: var(--heritage-primary-dark);
  font-size: 12px;
  white-space: nowrap;
}
.map-summary strong {
  font-size: 15px;
}
.map-summary .window-pill {
  background: #f5e8c9;
  color: #805b16;
  font-weight: 600;
}
.map-summary .missing-geo {
  background: #fbf0e6;
  color: #9b5b37;
}
.answer-context {
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid #d6e4dc;
  border-left: 4px solid var(--heritage-primary);
  border-radius: 12px;
  background: #f2f8f4;
}
.context-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.context-head > div:first-child {
  display: flex;
  align-items: baseline;
  gap: 9px;
  flex-wrap: wrap;
}
.context-kicker {
  color: var(--heritage-terracotta);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
}
.context-head strong {
  color: var(--heritage-primary-dark);
  font-size: 13px;
}
.context-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}
.focus-list {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  align-items: center;
  margin-top: 9px;
}
.focus-chip {
  padding: 5px 9px;
  border: 1px solid #cadfd4;
  border-radius: 999px;
  background: #fffdf8;
  color: var(--heritage-ink);
  font-size: 12px;
  cursor: pointer;
}
.focus-chip:hover {
  border-color: var(--heritage-primary);
}
.focus-chip small {
  color: var(--heritage-muted);
  font-size: 11px;
}
.focus-missing {
  color: #9b6a20;
  font-size: 12px;
}
.map-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding: 10px 12px;
  border: 1px solid #eadfce;
  border-radius: 12px;
  background: #fbf8f1;
}
.year-mode {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.toolbar-label {
  color: var(--heritage-muted);
  font-size: 12px;
  font-weight: 600;
}
.toolbar-hint {
  color: #9c9486;
  font-size: 12px;
}
.map-filters {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.map-filters .el-select {
  width: 142px;
}
.world-chart {
  width: 100%;
  height: 500px;
  margin-top: 8px;
  transition: opacity 0.2s ease;
}
.chart-loading {
  opacity: 0.55;
}
.state-panel {
  min-height: 300px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 14px;
  border-radius: 14px;
  background: #faf6ed;
  color: var(--heritage-muted);
  font-size: 14px;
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
.point-detail {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-top: 6px;
  padding: 11px 14px;
  border: 1px solid #d7e3db;
  border-radius: 12px;
  background: #f4f9f5;
}
.point-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}
.point-title strong {
  font-size: 14px;
}
.point-title span {
  color: var(--heritage-muted);
  font-family: Consolas, monospace;
  font-size: 11px;
}
.point-info p {
  margin: 4px 0 0;
  color: #5f6c64;
  font-size: 12px;
  line-height: 1.6;
}
.loading-text {
  color: var(--heritage-muted);
}
.point-actions {
  display: flex;
  align-items: center;
  gap: 3px;
}
.source-note {
  margin: 6px 0 0;
  color: #968d7b;
  font-size: 12px;
  line-height: 1.65;
}
@media (max-width: 720px) {
  .heritage-panel {
    padding: 18px 15px 14px;
  }
  .map-summary {
    justify-content: flex-start;
  }
  .world-chart {
    height: 400px;
  }
  .map-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
  .map-filters .el-select {
    flex: 1;
    width: auto;
  }
}
</style>
