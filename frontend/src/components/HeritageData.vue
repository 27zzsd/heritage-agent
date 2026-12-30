<template>
  <div class="data-page">
    <header class="data-header">
      <div class="brand">
        <div class="brand-mark">
          <el-icon :size="22"><Connection /></el-icon>
        </div>
        <div>
          <h1>遗产查询与管理</h1>
          <span>世界遗产知识图谱</span>
        </div>
      </div>
      <div class="header-actions">
        <el-tag v-if="adminUnlocked" type="success" effect="plain">管理员</el-tag>
        <el-tag v-else type="info" effect="plain">只读</el-tag>
        <el-button text :icon="Back" @click="goBack">{{ loggedIn ? '返回对话' : '去登录' }}</el-button>
      </div>
    </header>

    <main class="data-content">
      <nav class="page-tabs" aria-label="遗产查询与管理导航">
        <button
          type="button"
          class="page-tab"
          :class="{ active: activeTab === 'lookup' }"
          data-testid="tab-lookup"
          @click="activeTab = 'lookup'"
        >
          遗产查询
        </button>
        <button
          type="button"
          class="page-tab"
          :class="{ active: activeTab === 'admin' }"
          data-testid="tab-admin"
          @click="activeTab = 'admin'"
        >
          数据管理
          <span v-if="adminUnlocked" class="tab-unlocked">已解锁</span>
        </button>
      </nav>

      <section v-if="activeTab === 'lookup'" class="panel" data-testid="lookup-panel">
        <div class="panel-head compact">
          <h2>遗产查询</h2>
          <span class="hint">
            {{ lookupFromAnswer
              ? (lookupLoading ? '正在读取回答涉及的遗产…' : `回答涉及 ${searchResult?.items?.length ?? 0} 处遗产`)
              : '中文名 / 英文名 / 别名 / 编号' }}
          </span>
        </div>
        <div class="lookup-row">
          <el-input
            v-model="searchKeyword"
            placeholder="例如：长城、438、Angkor"
            clearable
            @keyup.enter="searchAction"
          >
            <template #append>
              <el-button :icon="Search" :loading="searchLoading" @click="searchAction">查询</el-button>
            </template>
          </el-input>
        </div>
        <p v-if="searchError" class="error-text">{{ searchError }}</p>
        <template v-if="searchResult">
          <div class="result-meta">
            找到 {{ searchResult.total }} 条
            <span v-if="searchResult.missing_ids?.length">
              · 另有 {{ searchResult.missing_ids.length }} 个编号当前不在图谱中
            </span>
          </div>
          <div v-if="searchResult.items.length" class="lookup-results">
            <button
              v-for="item in searchResult.items"
              :key="item.id"
              type="button"
              class="lookup-result"
              @click="inspectHeritage(item.id)"
            >
              <span class="lookup-main">
                <strong>{{ item.display_name }}</strong>
                <small>{{ itemMeta(item) }}</small>
                <em v-if="item.data_status === 'local_added'" class="local-tag">本地测试数据</em>
                <em v-else-if="item.data_status === 'local_modified'" class="local-tag modified">管理员已修改</em>
              </span>
              <el-icon><ArrowRight /></el-icon>
            </button>
          </div>
          <el-empty v-else :description="emptyDescription" :image-size="64" />
        </template>
      </section>

      <template v-if="activeTab === 'admin'">
        <section
          v-if="!adminUnlocked"
          class="panel login-panel"
          data-testid="admin-login-panel"
        >
          <div class="panel-head compact">
            <h2>管理员解锁</h2>
          </div>
          <p class="hint">解锁后可新增、编辑、删除，并管理回收站和测试数据。</p>
          <div class="password-row">
            <el-input
              v-model="adminPassword"
              type="password"
              show-password
              placeholder="管理员密码"
              @keyup.enter="adminLoginAction"
            />
            <el-button
              type="primary"
              :icon="Unlock"
              :loading="adminLoading"
              @click="adminLoginAction"
            >
              解锁
            </el-button>
          </div>
          <p v-if="adminError" class="error-text">{{ adminError }}</p>
          <p class="tiny-note">密码配置在 backend/.env 的 ADMIN_PASSWORD。</p>
        </section>

        <section
          v-else
          class="panel admin-panel"
          data-testid="admin-panel"
        >
          <div class="panel-head compact">
            <div>
              <h2>数据管理</h2>
              <p class="hint">修改实时生效；删除进入回收站。</p>
            </div>
            <el-button size="small" :icon="Lock" @click="lockAdmin">锁定</el-button>
          </div>

          <div class="admin-views">
            <button
              type="button"
              class="admin-view-tab"
              :class="{ active: adminView === 'active' }"
              @click="switchAdminView('active')"
            >
              遗产数据
            </button>
            <button
              type="button"
              class="admin-view-tab"
              :class="{ active: adminView === 'trash' }"
              @click="switchAdminView('trash')"
            >
              回收站
              <span v-if="trashData.total" class="count-badge">{{ trashData.total }}</span>
            </button>
          </div>

          <template v-if="adminView === 'active'">
            <div class="admin-actions">
              <el-button type="primary" :icon="Plus" @click="openCreate">新增</el-button>
              <el-button :icon="Upload" @click="openImport">批量导入</el-button>
              <el-button
                :icon="Download"
                :loading="exportLoading"
                title="仅导出本地新增的测试数据，可再次导入"
                @click="exportCurrent"
              >
                导出测试数据
              </el-button>
            </div>

            <div class="admin-filters">
              <el-input
                v-model="adminFilters.keyword"
                placeholder="名称 / 别名 / 编号"
                clearable
                @keyup.enter="loadAdminList"
              />
              <el-select v-model="adminFilters.category" placeholder="全部类别" clearable>
                <el-option
                  v-for="c in adminMeta.categories"
                  :key="c.code"
                  :label="c.name_zh"
                  :value="c.code"
                />
              </el-select>
              <el-select v-model="adminFilters.country" placeholder="全部国家" clearable filterable>
                <el-option
                  v-for="c in adminMeta.countries"
                  :key="c.iso"
                  :label="`${c.name_zh || c.name_en} (${c.iso})`"
                  :value="c.iso"
                />
              </el-select>
              <el-checkbox v-model="adminFilters.test_only" border>只看测试数据</el-checkbox>
              <el-button :icon="Search" :loading="adminListLoading" @click="loadAdminList">查询</el-button>
              <el-button :icon="Refresh" @click="resetAdminFilters">重置</el-button>
            </div>

            <p v-if="adminListError" class="error-text">{{ adminListError }}</p>
            <div v-if="adminListData">
              <div class="table-meta">
                共 {{ adminListData.total }} 条，当前显示 {{ adminListData.items.length }} 条
              </div>
              <el-table :data="adminListData.items" class="admin-table" max-height="460">
                <el-table-column prop="id" label="编号" width="86" />
                <el-table-column prop="display_name" label="名称" min-width="220" show-overflow-tooltip />
                <el-table-column prop="year_inscribed" label="年份" width="72" />
                <el-table-column prop="category_zh" label="类别" width="132" />
                <el-table-column prop="countries_text" label="国家" min-width="140" show-overflow-tooltip />
                <el-table-column label="操作" width="212" fixed="right">
                  <template #default="{ row }">
                    <el-button link type="primary" :icon="View" @click="viewFromAdmin(row.id)">查看</el-button>
                    <el-button link type="primary" :icon="Edit" @click="openEdit(row.id)">编辑</el-button>
                    <el-button link type="danger" :icon="Delete" @click="deleteAction(row)">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </template>

          <template v-else>
            <div class="trash-head">
              <span class="muted-line">
                共 {{ trashData.total }} 条 · 恢复后保留原有国家、类别、地区和标准关系
              </span>
              <el-button
                size="small"
                type="danger"
                plain
                :icon="Delete"
                :disabled="!trashData.items.length"
                @click="emptyTrashAction"
              >
                清空回收站
              </el-button>
            </div>
            <el-table
              v-if="trashData.items.length"
              v-loading="trashLoading"
              :data="trashData.items"
              class="admin-table trash-table"
              max-height="460"
              data-testid="trash-table"
            >
              <el-table-column prop="id" label="编号" width="86" />
              <el-table-column prop="display_name" label="名称" min-width="220" show-overflow-tooltip />
              <el-table-column prop="category_zh" label="类别" width="130" />
              <el-table-column prop="countries_text" label="国家" min-width="130" show-overflow-tooltip />
              <el-table-column prop="deleted_at" label="删除时间" width="156" />
              <el-table-column label="操作" width="160" fixed="right">
                <template #default="{ row }">
                  <el-button link type="primary" @click="restoreAction(row)">恢复</el-button>
                  <el-button link type="danger" @click="purgeAction(row)">彻底删除</el-button>
                </template>
              </el-table-column>
            </el-table>
            <el-empty v-else description="回收站为空" :image-size="72" />
          </template>
        </section>
      </template>

      <section
        v-if="activeTab !== 'admin' && heritageDetail"
        ref="detailRef"
        class="panel detail-panel"
        data-testid="detail-panel"
      >
        <div class="panel-head compact">
          <div>
            <h2>{{ heritageDetail.display_name }}</h2>
            <span class="detail-meta">
              #{{ heritageDetail.id }} · {{ heritageDetail.year_inscribed }} 年 · {{ heritageDetail.category_zh }}
            </span>
          </div>
          <el-tag :type="detailSource.type" effect="plain">{{ detailSource.text }}</el-tag>
        </div>

        <div v-if="detailLoading" class="muted-line">正在读取节点…</div>
        <template v-else>
          <div class="chain-board">
            <div class="chain-main">
              <span class="chain-type">Heritage</span>
              <strong>{{ heritageDetail.display_name }}</strong>
              <small>id = {{ heritageDetail.id }}</small>
            </div>
            <div v-if="chainRelations.length" class="chain-relations">
              <div v-for="relation in chainRelations" :key="relation.label" class="chain-relation">
                <span class="relation-name">{{ relation.label }}</span>
                <el-icon><ArrowRight /></el-icon>
                <span class="relation-type">{{ relation.nodeType }}</span>
                <span class="relation-value">{{ relation.value }}</span>
              </div>
            </div>
            <span v-else class="muted-line">该本地记录暂无国家、类别、地区或标准关系。</span>
          </div>

          <div class="fact-grid">
            <div v-if="heritageDetail.name_zh || heritageDetail.name_en" class="fact">
              <span>中文名 / 英文名</span>
              <strong>{{ heritageDetail.name_zh || '—' }} / {{ heritageDetail.name_en || '—' }}</strong>
            </div>
            <div v-if="heritageDetail.year_inscribed !== null && heritageDetail.year_inscribed !== undefined" class="fact">
              <span>列入年份</span>
              <strong>{{ heritageDetail.year_inscribed }}</strong>
            </div>
            <div v-if="heritageDetail.category_code || heritageDetail.category_zh" class="fact">
              <span>类别</span>
              <strong>{{ heritageDetail.category_zh }}（{{ heritageDetail.category_code }}）</strong>
            </div>
            <div v-if="heritageDetail.region" class="fact">
              <span>地区</span>
              <strong>{{ heritageDetail.region_zh }}（{{ heritageDetail.region }}）</strong>
            </div>
            <div v-if="heritageDetail.countries.length" class="fact">
              <span>所在国家</span>
              <strong>
                {{ heritageDetail.countries.map((c) => `${c.name_zh || c.name_en} (${c.iso})`).join('、') || '—' }}
              </strong>
            </div>
            <div v-if="heritageDetail.criteria_codes.length" class="fact">
              <span>入选标准</span>
              <strong>
                {{ heritageDetail.criteria_codes.length ? heritageDetail.criteria_codes.map((c) => `(${c})`).join(' ') : '无' }}
              </strong>
            </div>
            <div v-if="heritageDetail.lat !== null && heritageDetail.lng !== null" class="fact">
              <span>代表点经纬度</span>
              <strong>{{ heritageDetail.lat ?? '—' }}, {{ heritageDetail.lng ?? '—' }}</strong>
            </div>
            <div v-if="heritageDetail.area_hectares !== null || heritageDetail.danger" class="fact">
              <span>面积 / 濒危</span>
              <strong>{{ heritageDetail.area_hectares ?? '—' }} 公顷 / {{ heritageDetail.danger ? '是' : '否' }}</strong>
            </div>
          </div>

          <details class="more-details">
            <summary>别名、简介与原始字段</summary>
            <div class="more-content">
              <p v-if="heritageDetail.aliases.length">
                <b>别名：</b>{{ heritageDetail.aliases.join('；') }}
              </p>
              <p v-if="heritageDetail.description_zh">
                <b>中文简介：</b>{{ heritageDetail.description_zh }}
              </p>
              <p v-if="heritageDetail.description_en">
                <b>英文简介：</b>{{ heritageDetail.description_en }}
              </p>
              <pre class="json-box">{{ pretty(heritageDetail) }}</pre>
            </div>
          </details>
        </template>
      </section>
    </main>

    <el-dialog
      v-model="formVisible"
      :title="formMode === 'create' ? '新增本地数据' : `编辑遗产 #${form.id}`"
      width="780px"
      destroy-on-close
    >
      <el-form label-position="top" class="heritage-form">
        <el-form-item label="名称" required>
          <el-input v-model="form.name_zh" placeholder="例如：长城 / 斗罗大陆" data-testid="form-name" />
        </el-form-item>
        <el-form-item label="介绍">
          <el-input
            v-model="form.description_zh"
            type="textarea"
            :rows="7"
            placeholder="把关于它的介绍整段粘贴进来；系统会尝试识别年份、类别、国家、地区、入选标准、坐标等，没有提到的信息保持为空。"
            data-testid="form-description"
          />
        </el-form-item>
        <div v-if="formMode === 'create'" class="extract-row">
          <el-button
            :icon="MagicStick"
            :loading="extractLoading"
            :disabled="!form.description_zh.trim()"
            data-testid="auto-extract"
            @click="autoExtract"
          >
            自动识别
          </el-button>
          <span class="extract-hint">只识别介绍里明确写到的信息，其余字段保持为空</span>
        </div>
        <div v-if="extractAttempted" class="extract-preview" data-testid="extract-preview">
          <template v-if="extractSummary.length">
            <span v-for="item in extractSummary" :key="item" class="extract-chip">{{ item }}</span>
          </template>
          <span v-else class="extract-hint">没有识别到其他字段，将只保存名称和介绍。</span>
        </div>

        <el-collapse v-model="formAdvanced" class="form-advanced">
          <el-collapse-item name="more">
            <template #title>
              <span class="advanced-title">其他字段</span>
              <span class="advanced-hint">都可留空，可手动补充或修改</span>
            </template>
            <div class="form-grid">
              <el-form-item label="遗产编号">
                <el-input v-model="form.id" :disabled="formMode === 'edit'" placeholder="创建时留空自动生成" />
              </el-form-item>
              <el-form-item label="英文名">
                <el-input v-model="form.name_en" />
              </el-form-item>
              <el-form-item label="列入年份">
                <el-input-number v-model="form.year_inscribed" :min="1000" :max="2100" :controls="false" />
              </el-form-item>
              <el-form-item label="类别">
                <el-select v-model="form.category_code" placeholder="未填写" clearable>
                  <el-option
                    v-for="c in adminMeta.categories"
                    :key="c.code"
                    :label="`${c.name_zh}（${c.code}）`"
                    :value="c.code"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="地区">
                <el-select v-model="form.region" placeholder="未填写" clearable>
                  <el-option
                    v-for="r in adminMeta.regions"
                    :key="r.name"
                    :label="r.name_zh || r.name"
                    :value="r.name"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="所属国家（可多选）" class="span-2">
                <el-select v-model="form.countries" multiple filterable collapse-tags placeholder="未填写" clearable>
                  <el-option
                    v-for="c in adminMeta.countries"
                    :key="c.iso"
                    :label="`${c.name_zh || c.name_en}（${c.iso}）`"
                    :value="c.iso"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="入选标准（可多选）" class="span-2">
                <el-select v-model="form.criteria_codes" multiple placeholder="未填写" clearable>
                  <el-option v-for="c in adminMeta.criteria" :key="c.code" :label="`(${c.code})`" :value="c.code" />
                </el-select>
              </el-form-item>
              <el-form-item label="纬度">
                <el-input-number v-model="form.lat" :precision="6" :step="0.1" :controls="false" />
              </el-form-item>
              <el-form-item label="经度">
                <el-input-number v-model="form.lng" :precision="6" :step="0.1" :controls="false" />
              </el-form-item>
              <el-form-item label="面积（公顷）">
                <el-input-number v-model="form.area_hectares" :min="0" :precision="2" :controls="false" />
              </el-form-item>
              <el-form-item label="濒危名录">
                <el-switch v-model="form.danger" active-text="是" inactive-text="否" />
              </el-form-item>
            </div>
            <el-form-item label="别名（换行或逗号分隔）">
              <el-input v-model="form.aliasesText" type="textarea" :rows="2" />
            </el-form-item>
            <el-form-item label="英文简介">
              <el-input v-model="form.description_en" type="textarea" :rows="3" />
            </el-form-item>
            <el-form-item label="来源链接（仅内部追溯）">
              <el-input v-model="form.source_url" />
            </el-form-item>
          </el-collapse-item>
        </el-collapse>
      </el-form>
      <p class="form-note">
        <el-icon><WarningFilled /></el-icon>
        新增记录会标记为本地测试/维护数据；只写本地 heritage 图谱，删除会进入回收站。
      </p>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="formSaving" @click="saveHeritage">
          {{ formMode === 'create' ? '创建' : '保存修改' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="批量导入遗产" width="760px" destroy-on-close>
      <p class="dialog-hint">
        JSON 数组，一次最多 100 条。先校验，全部通过后再导入；内置示例是一套不自动写入的虚构测试集。
      </p>
      <div class="import-actions">
        <el-button :icon="Document" @click="chooseImportFile">选择 JSON 文件</el-button>
        <el-button text type="primary" @click="fillImportExample">载入测试集</el-button>
        <input
          ref="fileInput"
          type="file"
          accept=".json,application/json"
          class="hidden-file"
          @change="onImportFile"
        />
      </div>
      <el-input
        v-model="importText"
        type="textarea"
        :rows="12"
        placeholder='[{"id":"990101","name_zh":"【虚构】示例","year_inscribed":2026,...}]'
        @input="resetImportPreview"
      />
      <div v-if="importPreview" class="import-preview" data-testid="import-preview">
        <div class="import-summary">
          <el-tag :type="importPreview.failed ? 'warning' : 'success'">
            通过 {{ importPreview.valid }} / 共 {{ importPreview.total }}
          </el-tag>
          <el-tag v-if="importPreview.failed" type="danger">
            失败 {{ importPreview.failed }}
          </el-tag>
        </div>
        <div v-if="importFailures.length" class="import-issues">
          <div v-for="item in importFailures" :key="item.row">
            第 {{ item.row }} 行<span v-if="item.id">（{{ item.id }}）</span>：{{ item.message }}
          </div>
        </div>
        <p v-else class="muted-line">全部通过，可以导入。</p>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button :loading="importChecking" :disabled="!importText.trim()" @click="validateImport">
          校验
        </el-button>
        <el-button type="primary" :loading="importSaving" :disabled="!canImport" @click="runImport">
          导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowRight,
  Back,
  CircleCheck,
  Connection,
  Delete,
  Document,
  Download,
  Edit,
  InfoFilled,
  Loading,
  Lock,
  MagicStick,
  Plus,
  Refresh,
  Search,
  Unlock,
  Upload,
  View,
  WarningFilled
} from '@element-plus/icons-vue'
import {
  adminLogin,
  createHeritage,
  deleteHeritage,
  emptyTrash,
  exportHeritages,
  getAdminHeritages,
  getAdminMeta,
  getHeritageDetail,
  getHeritagesByIds,
  getTrash,
  extractHeritageFields,
  getTrace,
  importHeritages,
  purgeHeritage,
  restoreHeritage,
  searchHeritages,
  updateHeritage
} from '../api/data'
import { clearAdminToken, getAdminToken, saveAdminToken } from '../utils/adminAuth'
import { hasValidSession } from '../utils/auth'
import { DEMO_IMPORT_ITEMS } from '../utils/demoImportData'

const route = useRoute()
const router = useRouter()
const loggedIn = ref(hasValidSession())
const activeTab = ref('lookup')

const traceId = ref('')
const traceLoading = ref(false)
const traceError = ref('')
const traceData = ref(null)
const activeSteps = ref([])

const searchKeyword = ref('')
const searchLoading = ref(false)
const searchError = ref('')
const searchResult = ref(null)
const lookupFromAnswer = ref(false)
const lookupLoading = ref(false)

const heritageDetail = ref(null)
const detailLoading = ref(false)
const detailRef = ref(null)

const adminToken = ref('')
const adminUnlocked = ref(false)
const adminPassword = ref('')
const adminLoading = ref(false)
const adminError = ref('')
const adminMeta = ref({ categories: [], regions: [], countries: [], criteria: [] })
const adminFilters = reactive({ keyword: '', category: '', country: '', test_only: false })
const adminListLoading = ref(false)
const adminListError = ref('')
const adminListData = ref(null)
const adminView = ref('active')
const trashData = ref({ total: 0, items: [] })
const trashLoading = ref(false)

const exportLoading = ref(false)
const importVisible = ref(false)
const importText = ref('')
const importPreview = ref(null)
const validatedImportText = ref('')
const importChecking = ref(false)
const importSaving = ref(false)
const importFailures = computed(() =>
  (importPreview.value?.results || []).filter((item) => item.status === 'failed')
)
const canImport = computed(() => {
  const preview = importPreview.value
  return (
    !!preview &&
    preview.failed === 0 &&
    preview.valid > 0 &&
    validatedImportText.value === importText.value.trim()
  )
})

const formVisible = ref(false)
const formMode = ref('create')
const formSaving = ref(false)
const formAdvanced = ref([])
const extractLoading = ref(false)
const extractAttempted = ref(false)
const extractResult = ref(null)
const form = reactive({
  id: '',
  name_zh: '',
  name_en: '',
  year_inscribed: null,
  category_code: '',
  region: '',
  countries: [],
  criteria_codes: [],
  aliasesText: '',
  lat: null,
  lng: null,
  danger: false,
  area_hectares: null,
  description_zh: '',
  description_en: '',
  source_url: ''
})

const shortTrace = computed(() => (traceId.value ? `${traceId.value.slice(0, 10)}…` : ''))
const emptyDescription = computed(() => {
  if (searchResult.value?.missing_ids?.length) {
    return "部分编号当前不在图谱中（可能已移入回收站或被彻底删除）"
  }
  if (lookupFromAnswer.value) return '本次回答没有关联到当前图谱中的遗产'
  return '未找到匹配的遗产'
})

const extractSummary = computed(() => {
  const data = extractResult.value
  if (!data) return []
  const result = []
  if (data.year_inscribed !== undefined && data.year_inscribed !== null) {
    result.push(`年份 ${data.year_inscribed}`)
  }
  if (data.category_code) result.push(`类别 ${categoryLabel(data.category_code)}`)
  if (data.region) result.push(`地区 ${regionLabel(data.region)}`)
  if (data.countries?.length) {
    result.push(`国家 ${data.countries.map((code) => countryLabel(code)).join('、')}`)
  }
  if (data.criteria_codes?.length) {
    result.push(`标准 ${data.criteria_codes.map((code) => `(${code})`).join(' ')}`)
  }
  if (data.aliases?.length) result.push(`别名 ${data.aliases.join('、')}`)
  if (data.lat !== undefined && data.lng !== undefined) {
    result.push(`坐标 ${data.lat}, ${data.lng}`)
  }
  if (data.area_hectares !== undefined) result.push(`面积 ${data.area_hectares} 公顷`)
  if (data.danger === true) result.push('濒危名录')
  return result
})

const verificationMetrics = computed(() => {
  const v = traceData.value?.verification
  if (!v) return []
  const metrics = [
    { label: '工具', value: v.tool_call_count },
    { label: '节点', value: v.node_count },
    { label: '有效', value: v.active_count, tone: 'ok' }
  ]
  if (v.trashed_count) metrics.push({ label: '回收站', value: v.trashed_count, tone: 'warn' })
  if (v.missing_count) metrics.push({ label: '不存在', value: v.missing_count, tone: 'danger' })
  if (v.modified_count) metrics.push({ label: '已修改', value: v.modified_count, tone: 'warn' })
  if (v.local_added_count) metrics.push({ label: '新增', value: v.local_added_count, tone: 'warn' })
  if (v.unknown_count) metrics.push({ label: '未标记', value: v.unknown_count, tone: 'warn' })
  return metrics
})

const relatedHeritages = computed(() => {
  const found = new Map()
  for (const step of traceData.value?.tool_calls || []) {
    collectHeritageNodes(step.result, found)
  }
  return [...found.values()]
})
const relatedPreview = computed(() => relatedHeritages.value.slice(0, 24))
const nodeFlags = computed(() => {
  const flags = {}
  for (const item of traceData.value?.verification?.items || []) {
    const id = String(item.id)
    if (item.current_status === 'trash') {
      flags[id] = { text: '回收站', tone: 'danger' }
    } else if (item.current_status === 'missing') {
      flags[id] = { text: '不存在', tone: 'danger' }
    } else if (item.data_status === 'local_added') {
      flags[id] = { text: '本地新增', tone: 'warn' }
    } else if (item.data_status === 'modified') {
      flags[id] = { text: '已修改', tone: 'warn' }
    } else if (item.data_status === 'unknown') {
      flags[id] = { text: '未标记', tone: 'muted' }
    }
  }
  return flags
})

const chainRelations = computed(() => {
  const detail = heritageDetail.value
  if (!detail) return []
  const relations = []
  if (detail.category_zh || detail.category_code) {
    relations.push({
      label: 'HAS_CATEGORY',
      nodeType: 'Category',
      value: detail.category_zh || detail.category_code
    })
  }
  for (const c of detail.countries) {
    relations.push({
      label: 'LOCATED_IN',
      nodeType: 'Country',
      value: `${c.name_zh || c.name_en}（${c.iso}）`
    })
  }
  if (detail.region) {
    relations.push({
      label: 'IN_REGION',
      nodeType: 'Region',
      value: detail.region_zh || detail.region
    })
  }
  if (detail.criteria_codes.length) {
    relations.push({
      label: 'MEETS_CRITERION',
      nodeType: 'Criterion',
      value: detail.criteria_codes.map((c) => `(${c})`).join(' ')
    })
  }
  return relations
})

const detailSource = computed(() => {
  if (heritageDetail.value?.data_status === 'local_added') {
    return { text: '本地新增', type: 'warning' }
  }
  if (heritageDetail.value?.data_status === 'local_modified') {
    return { text: '管理员已修改', type: 'warning' }
  }
  return { text: 'UNESCO 原始数据', type: 'success' }
})

function itemMeta(item) {
  const parts = [`#${item.id}`]
  if (item.year_inscribed !== null && item.year_inscribed !== undefined) {
    parts.push(`${item.year_inscribed} 年`)
  }
  const category = item.category_zh || item.category
  if (category) parts.push(category)
  if (item.countries_text) parts.push(item.countries_text)
  return parts.join(' · ')
}

function categoryLabel(code) {
  return adminMeta.value.categories.find((item) => item.code === code)?.name_zh || code
}

function regionLabel(name) {
  return adminMeta.value.regions.find((item) => item.name === name)?.name_zh || name
}

function countryLabel(iso) {
  const item = adminMeta.value.countries.find((row) => row.iso === iso)
  return item?.name_zh || item?.name_en || iso
}

function pretty(value) {
  return JSON.stringify(value, null, 2)
}

function shortJson(value) {
  const text = JSON.stringify(value || {})
  return text.length > 90 ? `${text.slice(0, 90)}…` : text
}

function collectHeritageNodes(value, found) {
  if (value === null || value === undefined) return
  if (Array.isArray(value)) {
    value.forEach((item) => collectHeritageNodes(item, found))
    return
  }
  if (typeof value !== 'object') return
  const hasMarker =
    value.year_inscribed !== undefined ||
    value.year !== undefined ||
    value.lat !== undefined ||
    value.lng !== undefined ||
    value.category !== undefined ||
    value.category_zh !== undefined
  if (
    value.id !== undefined &&
    (value.display_name || value.name_zh || value.name_en) &&
    hasMarker
  ) {
    const id = String(value.id)
    if (!found.has(id)) {
      found.set(id, {
        id,
        display_name: value.display_name || value.name_zh || value.name_en || id
      })
    }
  }
  Object.values(value).forEach((item) => collectHeritageNodes(item, found))
}

function goBack() {
  loggedIn.value = hasValidSession()
  router.push(loggedIn.value ? '/chat' : '/')
}

async function loadLinkedHeritages() {
  const idsParam = String(route.query.ids || '').trim()
  const traceParam = String(route.query.trace || '').trim()
  if (!idsParam && !traceParam) return
  activeTab.value = 'lookup'
  lookupFromAnswer.value = true
  searchError.value = ''
  searchResult.value = null
  heritageDetail.value = null
  lookupLoading.value = true
  searchLoading.value = true
  try {
    let ids = idsParam
      ? idsParam.split(',').map((item) => item.trim()).filter(Boolean)
      : []
    if (!ids.length && traceParam) {
      const trace = await getTrace(traceParam)
      const found = new Map()
      for (const step of trace.tool_calls || []) {
        collectHeritageNodes(step.result, found)
      }
      ids = [...found.keys()]
    }
    if (!ids.length) {
      searchResult.value = { total: 0, items: [], missing_ids: [] }
      searchKeyword.value = ''
      return
    }
    const data = await getHeritagesByIds(ids)
    searchResult.value = {
      total: data.total,
      items: data.items || [],
      missing_ids: data.missing_ids || []
    }
    if (searchResult.value.items.length === 1) {
      searchKeyword.value = searchResult.value.items[0].display_name
      await inspectHeritage(searchResult.value.items[0].id, false)
    } else {
      searchKeyword.value = ''
    }
  } catch (error) {
    searchError.value = error.message || '读取回答涉及的遗产失败'
  } finally {
    lookupLoading.value = false
    searchLoading.value = false
  }
}

async function searchAction() {
  const keyword = searchKeyword.value.trim()
  if (!keyword) {
    ElMessage.warning('请输入遗产名称或编号')
    return
  }
  searchLoading.value = true
  searchError.value = ''
  searchResult.value = null
  lookupFromAnswer.value = false
  try {
    searchResult.value = await searchHeritages(keyword, 20)
  } catch (error) {
    searchError.value = error.message || '查询失败'
  } finally {
    searchLoading.value = false
  }
}

async function inspectHeritage(id, scroll = true) {
  if (!id) return
  detailLoading.value = true
  try {
    heritageDetail.value = await getHeritageDetail(String(id))
    if (scroll) {
      await nextTick()
      detailRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  } catch (error) {
    heritageDetail.value = null
    if (error.code === 404) {
      ElMessage.warning('当前图谱中没有这条遗产，它可能已移入回收站或被彻底删除')
    } else {
      ElMessage.error(error.message || '读取遗产详情失败')
    }
  } finally {
    detailLoading.value = false
  }
}

function viewFromAdmin(id) {
  activeTab.value = 'lookup'
  inspectHeritage(id)
}

function clearAdminSession() {
  clearAdminToken()
  adminToken.value = ''
  adminUnlocked.value = false
  adminPassword.value = ''
  adminListData.value = null
  trashData.value = { total: 0, items: [] }
  adminView.value = 'active'
  formVisible.value = false
  importVisible.value = false
  resetImportPreview()
}

function handleAdminError(error, showInEntry = true) {
  if (error.status === 401 || error.status === 403) {
    clearAdminSession()
    if (showInEntry) adminError.value = '管理员登录已失效，请重新输入密码'
    ElMessage.warning('管理员登录已失效，请重新解锁')
    return true
  }
  return false
}

async function loadAdminMeta() {
  adminMeta.value = await getAdminMeta(adminToken.value)
}

async function loadAdminList() {
  if (!adminUnlocked.value) return
  adminListLoading.value = true
  adminListError.value = ''
  try {
    adminListData.value = await getAdminHeritages(
      {
        keyword: adminFilters.keyword,
        category: adminFilters.category,
        country: adminFilters.country,
        test_only: adminFilters.test_only,
        limit: 100
      },
      adminToken.value
    )
  } catch (error) {
    if (!handleAdminError(error)) adminListError.value = error.message || '管理员检索失败'
  } finally {
    adminListLoading.value = false
  }
}

async function loadTrash() {
  if (!adminUnlocked.value) return
  trashLoading.value = true
  try {
    trashData.value = await getTrash(adminToken.value)
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '读取回收站失败')
  } finally {
    trashLoading.value = false
  }
}

async function switchAdminView(view) {
  adminView.value = view
  if (view === 'trash') await loadTrash()
  else await loadAdminList()
}

function resetAdminFilters() {
  adminFilters.keyword = ''
  adminFilters.category = ''
  adminFilters.country = ''
  adminFilters.test_only = false
  loadAdminList()
}

async function adminLoginAction() {
  const password = adminPassword.value.trim()
  if (!password) {
    adminError.value = '请输入管理员密码'
    return
  }
  adminLoading.value = true
  adminError.value = ''
  try {
    const data = await adminLogin(password)
    saveAdminToken(data.access_token)
    adminToken.value = data.access_token
    adminUnlocked.value = true
    adminPassword.value = ''
    adminFilters.test_only = false
    await loadAdminMeta()
    await Promise.all([loadAdminList(), loadTrash()])
    ElMessage.success('管理员已解锁')
  } catch (error) {
    adminError.value = error.message || '管理员登录失败'
  } finally {
    adminLoading.value = false
  }
}

function lockAdmin() {
  clearAdminSession()
  adminError.value = ''
  ElMessage.info('已锁定管理员模式')
}

async function restoreAdminSession() {
  const token = getAdminToken()
  if (!token) return
  adminToken.value = token
  try {
    await loadAdminMeta()
    adminUnlocked.value = true
    await Promise.all([loadAdminList(), loadTrash()])
  } catch (error) {
    if (!handleAdminError(error, false)) {
      adminError.value = error.message || '管理员登录状态检查失败'
    }
  }
}

function resetForm() {
  Object.assign(form, {
    id: '',
    name_zh: '',
    name_en: '',
    year_inscribed: null,
    category_code: '',
    region: '',
    countries: [],
    criteria_codes: [],
    aliasesText: '',
    lat: null,
    lng: null,
    danger: false,
    area_hectares: null,
    description_zh: '',
    description_en: '',
    source_url: ''
  })
}

function resetExtractState() {
  extractAttempted.value = false
  extractResult.value = null
}

function clearExtractedFields() {
  Object.assign(form, {
    name_en: '',
    year_inscribed: null,
    category_code: '',
    region: '',
    countries: [],
    criteria_codes: [],
    aliasesText: '',
    lat: null,
    lng: null,
    danger: false,
    area_hectares: null,
    source_url: ''
  })
}

function applyExtractedFields(data) {
  if (data.year_inscribed !== undefined) form.year_inscribed = data.year_inscribed
  if (data.category_code) form.category_code = data.category_code
  if (data.region) form.region = data.region
  if (data.countries?.length) form.countries = [...data.countries]
  if (data.criteria_codes?.length) form.criteria_codes = [...data.criteria_codes]
  if (data.aliases?.length) form.aliasesText = data.aliases.join('\n')
  if (data.lat !== undefined && data.lng !== undefined) {
    form.lat = data.lat
    form.lng = data.lng
  }
  if (data.area_hectares !== undefined) form.area_hectares = data.area_hectares
  if (data.danger === true) form.danger = true
}

async function autoExtract() {
  if (!form.description_zh.trim()) {
    ElMessage.warning('请先填写介绍')
    return
  }
  extractLoading.value = true
  try {
    const data = await extractHeritageFields(
      form.name_zh.trim(),
      form.description_zh.trim(),
      adminToken.value
    )
    if (formMode.value === 'create') clearExtractedFields()
    applyExtractedFields(data)
    extractResult.value = data
    extractAttempted.value = true
    if (Object.keys(data).length) {
      ElMessage.success(`识别到 ${extractSummary.value.length} 项字段，可展开“其他字段”检查`)
    } else {
      ElMessage.info('没有识别到其他字段，将只保存名称和介绍')
    }
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '自动识别失败')
  } finally {
    extractLoading.value = false
  }
}

function openCreate() {
  resetForm()
  resetExtractState()
  formAdvanced.value = []
  formMode.value = 'create'
  formVisible.value = true
}

async function openEdit(id) {
  try {
    const detail = await getHeritageDetail(String(id))
    Object.assign(form, {
      id: detail.id,
      name_zh: detail.name_zh || '',
      name_en: detail.name_en || '',
      year_inscribed: detail.year_inscribed,
      category_code: detail.category_code || '',
      region: detail.region || '',
      countries: detail.iso_codes || [],
      criteria_codes: detail.criteria_codes || [],
      aliasesText: (detail.aliases || []).join('\n'),
      lat: detail.lat ?? null,
      lng: detail.lng ?? null,
      danger: Boolean(detail.danger),
      area_hectares: detail.area_hectares ?? null,
      description_zh: detail.description_zh || '',
      description_en: detail.description_en || '',
      source_url: detail.source_url || ''
    })
    resetExtractState()
    formAdvanced.value = []
    formMode.value = 'edit'
    formVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '读取遗产详情失败')
  }
}

function parseAliases(text) {
  return text
    .split(/[\n,，;；]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function buildPayload() {
  return {
    name_zh: form.name_zh.trim() || null,
    name_en: form.name_en.trim() || null,
    year_inscribed: form.year_inscribed,
    category_code: form.category_code || null,
    region: form.region || null,
    countries: [...form.countries],
    criteria_codes: [...form.criteria_codes],
    aliases: parseAliases(form.aliasesText),
    lat: form.lat,
    lng: form.lng,
    danger: form.danger,
    area_hectares: form.area_hectares,
    description_zh: form.description_zh.trim() || null,
    description_en: form.description_en.trim() || null,
    source_url: form.source_url.trim() || null
  }
}

async function saveHeritage() {
  if (!form.name_zh.trim() && !form.name_en.trim()) {
    ElMessage.warning('请填写名称')
    return
  }
  if ((form.lat === null || form.lat === '') !== (form.lng === null || form.lng === '')) {
    ElMessage.warning('纬度和经度需要同时填写，或同时留空')
    return
  }
  formSaving.value = true
  try {
    const payload = buildPayload()
    let saved
    if (formMode.value === 'create') {
      if (form.id.trim()) payload.id = form.id.trim()
      saved = await createHeritage(payload, adminToken.value)
    } else {
      saved = await updateHeritage(form.id, payload, adminToken.value)
    }
    formVisible.value = false
    if (formMode.value === 'create') adminFilters.test_only = true
    heritageDetail.value = saved || heritageDetail.value
    ElMessage.success(
      formMode.value === 'create'
        ? `新增成功${saved?.id ? `（编号 ${saved.id}）` : ''}`
        : '修改成功'
    )
    await Promise.all([loadAdminList(), loadTrash()])
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '保存失败')
  } finally {
    formSaving.value = false
  }
}

async function deleteAction(row) {
  try {
    await ElMessageBox.confirm(
      `确定把「${row.display_name}」（编号 ${row.id}）移入回收站吗？\n之后可以在“回收站”恢复。`,
      '移入回收站',
      {
        type: 'warning',
        confirmButtonText: '移入回收站',
        cancelButtonText: '取消'
      }
    )
  } catch {
    return
  }
  try {
    await deleteHeritage(row.id, adminToken.value)
    ElMessage.success('已移入回收站，可在回收站恢复')
    if (String(heritageDetail.value?.id) === String(row.id)) heritageDetail.value = null
    await Promise.all([loadAdminList(), loadTrash()])
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '删除失败')
  }
}

async function restoreAction(row) {
  try {
    await restoreHeritage(row.id, adminToken.value)
    ElMessage.success('已恢复到正式图谱')
    await Promise.all([loadAdminList(), loadTrash()])
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '恢复失败')
  }
}

async function purgeAction(row) {
  try {
    await ElMessageBox.confirm(
      `彻底删除「${row.display_name}」（编号 ${row.id}）后无法恢复，国家、类别、地区和标准关系也会一起删除。`,
      '彻底删除',
      {
        type: 'warning',
        confirmButtonText: '彻底删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger'
      }
    )
  } catch {
    return
  }
  try {
    await purgeHeritage(row.id, adminToken.value)
    ElMessage.success('已彻底删除')
    await loadTrash()
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '彻底删除失败')
  }
}

async function emptyTrashAction() {
  const count = trashData.value.total
  try {
    await ElMessageBox.confirm(
      `回收站中有 ${count} 条遗产。清空后会全部彻底删除，无法恢复。`,
      '清空回收站',
      {
        type: 'warning',
        confirmButtonText: '清空回收站',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger'
      }
    )
  } catch {
    return
  }
  try {
    const result = await emptyTrash(adminToken.value)
    ElMessage.success(`回收站已清空，共删除 ${result.deleted} 条`)
    await loadTrash()
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '清空回收站失败')
  }
}

function resetImportPreview() {
  importPreview.value = null
  validatedImportText.value = ''
}

function openImport() {
  importVisible.value = true
  resetImportPreview()
}

function fillImportExample() {
  importText.value = JSON.stringify(DEMO_IMPORT_ITEMS, null, 2)
  resetImportPreview()
}

function chooseImportFile() {
  fileInput.value?.click()
}

function onImportFile(event) {
  const file = event.target.files?.[0]
  if (!file) return
  if (file.size > 2 * 1024 * 1024) {
    ElMessage.warning('文件超过 2 MB，请缩小导入内容')
    event.target.value = ''
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    importText.value = String(reader.result || '')
    resetImportPreview()
  }
  reader.onerror = () => ElMessage.error('读取文件失败')
  reader.readAsText(file, 'utf-8')
  event.target.value = ''
}

function parseImportText() {
  let parsed
  try {
    parsed = JSON.parse(importText.value)
  } catch {
    ElMessage.error('JSON 格式不正确，请检查括号、引号和逗号')
    return null
  }
  if (!Array.isArray(parsed)) {
    ElMessage.error('最外层必须是 JSON 数组，例如 [{...}, {...}]')
    return null
  }
  if (!parsed.length) {
    ElMessage.warning('导入内容为空')
    return null
  }
  return parsed
}

async function validateImport() {
  const items = parseImportText()
  if (!items) return
  importChecking.value = true
  try {
    const data = await importHeritages(items, adminToken.value, true)
    importPreview.value = data
    validatedImportText.value = importText.value.trim()
    if (data.failed) {
      ElMessage.warning(`有 ${data.failed} 条未通过，请修正后重新校验`)
    } else {
      ElMessage.success(`校验通过：共 ${data.total} 条`)
    }
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '校验失败')
  } finally {
    importChecking.value = false
  }
}

async function runImport() {
  if (!canImport.value) {
    ElMessage.warning('请先校验当前 JSON 内容')
    return
  }
  const items = parseImportText()
  if (!items) return
  importSaving.value = true
  try {
    const result = await importHeritages(items, adminToken.value, false)
    if (result.imported) {
      adminFilters.test_only = true
      ElMessage.success(`已导入 ${result.imported} 条`)
      await Promise.all([loadAdminList(), loadTrash()])
    }
    if (result.failed) {
      ElMessage.warning(`另有 ${result.failed} 条未导入，请重新校验`)
      resetImportPreview()
    } else {
      importVisible.value = false
      importText.value = ''
      resetImportPreview()
    }
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '批量导入失败')
  } finally {
    importSaving.value = false
  }
}

function stampNow() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`
}

async function exportCurrent() {
  exportLoading.value = true
  try {
    const data = await exportHeritages(
      {
        keyword: adminFilters.keyword,
        category: adminFilters.category,
        country: adminFilters.country
      },
      adminToken.value
    )
    if (!data.items.length) {
      ElMessage.warning('当前没有符合条件的本地新增测试数据')
      return
    }
    const blob = new Blob([JSON.stringify(data.items, null, 2)], {
      type: 'application/json;charset=utf-8'
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `heritage-test-data-${stampNow()}.json`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    ElMessage.success(
      `已导出 ${data.count} 条测试数据${data.truncated ? '（数量过多，请缩小筛选范围）' : ''}`
    )
  } catch (error) {
    if (!handleAdminError(error)) ElMessage.error(error.message || '导出失败')
  } finally {
    exportLoading.value = false
  }
}

watch(
  () => [
    route.query.ids,
    route.query.trace,
    route.query.heritage
  ],
  async () => {
    const idsValue = String(route.query.ids || '').trim()
    const traceValue = String(route.query.trace || '').trim()
    const heritageId = String(route.query.heritage || '').trim()
    if (idsValue || traceValue) {
      await loadLinkedHeritages()
      return
    }
    if (heritageId) {
      activeTab.value = 'lookup'
      await inspectHeritage(heritageId, false)
      return
    }
    lookupFromAnswer.value = false
  },
  { immediate: true }
)

onMounted(async () => {
  loggedIn.value = hasValidSession()
  await restoreAdminSession()
})
</script>

<style scoped>
.data-page {
  min-height: 100vh;
  color: var(--heritage-ink);
  background:
    radial-gradient(circle at 8% 0%, rgba(200, 155, 60, 0.12), transparent 30%),
    radial-gradient(circle at 94% 10%, rgba(47, 107, 94, 0.08), transparent 27%),
    var(--heritage-bg);
}

.data-header {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 12px 28px;
  background: rgba(255, 253, 248, 0.93);
  border-bottom: 1px solid var(--heritage-line);
  backdrop-filter: blur(14px);
}

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
}

.brand-mark {
  width: 42px;
  height: 42px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 13px;
  color: #f4d78b;
  background: linear-gradient(145deg, #173f38, #2f6b5e);
  box-shadow: 0 6px 16px rgba(23, 63, 56, 0.2);
}

.brand h1 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 20px;
  line-height: 1.2;
}

.brand span {
  color: var(--heritage-muted);
  font-size: 12px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.data-content {
  width: min(1180px, 100%);
  margin: 0 auto;
  padding: 20px 24px 40px;
  box-sizing: border-box;
}

.page-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.page-tab {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 18px;
  border: 1px solid var(--heritage-line);
  border-radius: 999px;
  background: var(--heritage-surface);
  color: var(--heritage-muted);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.18s ease;
}

.page-tab:hover {
  color: var(--heritage-primary-dark);
  border-color: #bfd0c8;
}

.page-tab.active {
  color: #fff;
  border-color: var(--heritage-primary);
  background: var(--heritage-primary);
  box-shadow: 0 6px 16px rgba(47, 107, 94, 0.2);
}

.tab-unlocked {
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.2);
  font-size: 10px;
  font-weight: 500;
}

.panel {
  padding: 22px 24px 20px;
  margin-bottom: 18px;
  border: 1px solid var(--heritage-line);
  border-radius: 18px;
  background: var(--heritage-surface);
  box-shadow: 0 10px 28px rgba(72, 58, 34, 0.055);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.panel-head h2 {
  margin: 0;
  font-family: Georgia, 'Songti SC', 'SimSun', serif;
  font-size: 22px;
  line-height: 1.3;
}

.panel-head .hint {
  margin: 4px 0 0;
  font-size: 13px;
}

.hint,
.trace-tag,
.detail-meta,
.tiny-note,
.result-meta,
.table-meta {
  color: var(--heritage-muted);
  font-size: 12px;
}

.trace-tag {
  display: inline-block;
  margin-top: 5px;
  font-family: Consolas, monospace;
}

.empty-block,
.error-block {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 18px;
  padding: 20px;
  border: 1px dashed var(--heritage-line);
  border-radius: 14px;
  background: #faf7ef;
  color: var(--heritage-muted);
}

.empty-block > div,
.error-block > div {
  flex: 1;
}

.empty-block strong,
.error-block strong {
  color: var(--heritage-ink);
  font-size: 14px;
}

.empty-block p,
.error-block p {
  margin: 4px 0 0;
  line-height: 1.6;
  font-size: 13px;
}

.error-block {
  border-color: #e6b8aa;
  background: #fdf3ef;
  color: var(--heritage-terracotta);
}

.verify-card {
  display: flex;
  gap: 12px;
  margin-top: 16px;
  padding: 14px 16px;
  border: 1px solid #d5e5dc;
  border-left: 4px solid var(--heritage-primary);
  border-radius: 14px;
  background: #f0f8f3;
}

.verify-warning {
  border-color: #ead9b6;
  border-left-color: var(--heritage-gold);
  background: #fff8ea;
}

.verify-empty {
  border-color: var(--heritage-line);
  border-left-color: #9aa69f;
  background: #f7f5ef;
}

.verify-error {
  border-color: #e6c0b4;
  border-left-color: var(--heritage-terracotta);
  background: #fdf3ef;
}

.verify-icon {
  flex-shrink: 0;
  margin-top: 1px;
  color: var(--heritage-primary);
}

.verify-warning .verify-icon {
  color: #a97916;
}

.verify-empty .verify-icon {
  color: #7b8780;
}

.verify-error .verify-icon {
  color: var(--heritage-terracotta);
}

.verify-body {
  min-width: 0;
  flex: 1;
}

.verify-body > strong {
  font-size: 15px;
}

.verify-body > p {
  margin: 4px 0 0;
  color: #4f5d55;
  font-size: 13px;
  line-height: 1.65;
}

.verify-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 9px;
}

.verify-metrics span {
  padding: 2px 8px;
  border: 1px solid rgba(47, 107, 94, 0.16);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.6);
  color: #58655e;
  font-size: 11px;
}

.verify-metrics b {
  color: var(--heritage-primary-dark);
}

.verify-metrics .metric-warn b {
  color: #9b6d12;
}

.verify-metrics .metric-danger b {
  color: var(--heritage-terracotta);
}

.verify-note {
  margin: 7px 2px 0;
  color: #88918b;
  font-size: 11px;
  line-height: 1.5;
}

.question-box {
  margin-top: 16px;
  padding: 12px 14px;
  border: 1px solid #e8deca;
  border-left: 3px solid var(--heritage-gold);
  border-radius: 12px;
  background: #f6f1e6;
}

.field-label {
  display: block;
  margin-bottom: 4px;
  color: var(--heritage-terracotta);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.question-box p {
  margin: 0;
  font-size: 15px;
  line-height: 1.65;
}

.trace-block {
  margin-top: 18px;
}

.block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
  padding-bottom: 7px;
  border-bottom: 1px solid #eee5d6;
  color: #4e5a53;
  font-size: 13px;
  font-weight: 700;
}

.block-count {
  color: var(--heritage-muted);
  font-size: 12px;
  font-weight: 400;
}

.clean-collapse {
  border-top: 0;
  border-bottom: 0;
}

.step-index {
  width: 21px;
  height: 21px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-right: 8px;
  border-radius: 50%;
  background: var(--heritage-primary);
  color: #fff;
  font-size: 11px;
}

.step-tool {
  flex-shrink: 0;
  margin-right: 10px;
  font-size: 13px;
}

.step-args {
  min-width: 0;
  overflow: hidden;
  color: var(--heritage-muted);
  font-family: Consolas, monospace;
  font-size: 12px;
  font-weight: 400;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.step-columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.mini-label {
  margin-bottom: 5px;
  color: var(--heritage-muted);
  font-size: 11px;
  font-weight: 600;
}

.json-box {
  max-height: 280px;
  margin: 0;
  padding: 10px 12px;
  overflow: auto;
  border: 1px solid #e8dfcf;
  border-radius: 10px;
  background: #f8f4ea;
  color: #4e5a53;
  font-family: Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}

.related-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.related-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  padding: 6px 10px;
  border: 1px solid #ded4c2;
  border-radius: 999px;
  background: #fbf7ee;
  color: var(--heritage-ink);
  font-size: 13px;
  cursor: pointer;
}

.related-chip:hover {
  border-color: var(--heritage-primary);
  background: #eef6f1;
}

.related-chip small {
  color: var(--heritage-muted);
  font-size: 11px;
}

.chip-flag {
  padding: 1px 5px;
  border-radius: 5px;
  font-size: 10px;
  font-style: normal;
}

.flag-danger {
  background: #fbe7df;
  color: var(--heritage-terracotta);
}

.flag-warn {
  background: #fbf0d4;
  color: #8c6414;
}

.flag-muted {
  background: #ecebe6;
  color: #6d756f;
}

.answer-text {
  margin: 0;
  padding: 14px 16px;
  overflow: auto;
  border: 1px solid #e6dccb;
  border-radius: 12px;
  background: #faf7ef;
  color: #2f3d37;
  font-family: 'Microsoft YaHei', 'PingFang SC', sans-serif;
  font-size: 14px;
  line-height: 1.85;
  white-space: pre-wrap;
  word-break: break-word;
}

.muted-line {
  color: var(--heritage-muted);
  font-size: 13px;
  line-height: 1.6;
}

.error-text {
  margin: 10px 0 0;
  color: var(--heritage-terracotta);
  font-size: 13px;
}

.lookup-row {
  margin-top: 14px;
}

.lookup-results {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: 10px;
}

.lookup-result {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 13px;
  border: 1px solid var(--heritage-line);
  border-radius: 12px;
  background: #fbf8f1;
  color: var(--heritage-ink);
  text-align: left;
  cursor: pointer;
}

.lookup-result:hover {
  border-color: var(--heritage-primary);
  background: #f0f7f2;
}

.lookup-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.lookup-main strong {
  overflow: hidden;
  font-size: 14px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lookup-main small {
  color: var(--heritage-muted);
  font-size: 11px;
  line-height: 1.5;
}

.chain-board {
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.chain-main {
  display: flex;
  min-width: 190px;
  flex-direction: column;
  justify-content: center;
  padding: 16px;
  border-radius: 14px;
  background: linear-gradient(145deg, #1c473f, #2f6b5e);
  color: #f8f2e5;
}

.chain-type {
  color: #e4c372;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.chain-main strong {
  margin: 6px 0;
  font-size: 17px;
}

.chain-main small {
  color: rgba(248, 242, 229, 0.65);
  font-family: Consolas, monospace;
  font-size: 11px;
}

.chain-relations {
  display: grid;
  flex: 1;
  grid-template-columns: 1fr;
  gap: 7px;
  min-width: 280px;
}

.chain-relation {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 10px;
  border: 1px solid #e6decd;
  border-radius: 10px;
  background: #fbf8f0;
  font-size: 12px;
}

.relation-name {
  color: var(--heritage-terracotta);
  font-family: Consolas, monospace;
  font-size: 11px;
}

.relation-type {
  color: var(--heritage-primary-dark);
  font-size: 11px;
  font-weight: 700;
}

.relation-value {
  margin-left: 2px;
  min-width: 0;
  overflow: hidden;
  color: #4e5a53;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fact-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 9px;
  margin-top: 14px;
}

.fact {
  padding: 10px 12px;
  border: 1px solid #ece2d2;
  border-radius: 10px;
  background: #fbf8f2;
}

.fact span {
  display: block;
  margin-bottom: 4px;
  color: var(--heritage-muted);
  font-size: 11px;
}

.fact strong {
  display: block;
  color: #34433d;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.55;
  word-break: break-word;
}

.more-details {
  margin-top: 13px;
  color: var(--heritage-muted);
  font-size: 12px;
}

.more-details summary {
  cursor: pointer;
  color: var(--heritage-primary-dark);
  font-weight: 600;
}

.more-content {
  margin-top: 10px;
  color: #4e5a53;
  font-size: 13px;
  line-height: 1.75;
}

.more-content p {
  margin: 0 0 7px;
}

.more-content b {
  color: var(--heritage-ink);
}

.more-content .json-box {
  margin-top: 10px;
  max-height: 320px;
}

.tiny-note {
  margin: 9px 0 0;
}

.password-row {
  display: flex;
  gap: 10px;
  max-width: 540px;
  margin-top: 14px;
}

.login-panel .hint {
  margin-top: 8px;
}

.admin-views {
  display: flex;
  gap: 20px;
  margin-top: 16px;
  border-bottom: 1px solid var(--heritage-line);
}

.admin-view-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 2px 10px;
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--heritage-muted);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}

.admin-view-tab.active {
  color: var(--heritage-primary-dark);
  border-bottom-color: var(--heritage-primary);
}

.count-badge {
  min-width: 18px;
  padding: 1px 5px;
  border-radius: 999px;
  background: #f5e7c6;
  color: #8b6114;
  font-size: 11px;
  font-weight: 600;
  text-align: center;
}

.admin-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.admin-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
}

.admin-filters .el-input {
  width: 210px;
}

.admin-filters .el-select {
  width: 145px;
}

.admin-filters .el-checkbox {
  margin-right: 0;
}

.table-meta {
  margin: 12px 0 6px;
}

.admin-table {
  margin-top: 4px;
  border-radius: 10px;
}

.trash-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 14px;
}

.trash-table {
  margin-top: 10px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  column-gap: 18px;
}

.form-grid .span-2 {
  grid-column: span 2;
}

.heritage-form .el-select,
.heritage-form .el-input-number {
  width: 100%;
}

.form-advanced {
  margin-top: 4px;
  border-top: 1px solid var(--heritage-line);
  border-bottom: 0;
}

.advanced-title {
  color: var(--heritage-primary-dark);
  font-size: 13px;
  font-weight: 700;
}

.advanced-hint {
  margin-left: 8px;
  color: var(--heritage-muted);
  font-size: 12px;
}

.form-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 12px 0 0;
  color: var(--heritage-muted);
  font-size: 12px;
  line-height: 1.6;
}

.dialog-hint {
  margin: 0 0 10px;
  color: var(--heritage-muted);
  font-size: 13px;
  line-height: 1.65;
}

.import-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.hidden-file {
  display: none;
}

.import-preview {
  margin-top: 12px;
  padding: 12px;
  border: 1px solid var(--heritage-line);
  border-radius: 10px;
  background: #fbf8f1;
}

.import-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.import-issues {
  margin-top: 8px;
  color: var(--heritage-terracotta);
  font-size: 12px;
  line-height: 1.7;
}

@media (max-width: 800px) {
  .data-header {
    padding: 10px 16px;
  }

  .data-content {
    padding: 16px 12px 30px;
  }

  .panel {
    padding: 18px 15px 16px;
  }

  .page-tabs {
    flex-wrap: wrap;
  }

  .step-columns,
  .fact-grid,
  .lookup-results,
  .form-grid {
    grid-template-columns: 1fr;
  }

  .form-grid .span-2 {
    grid-column: auto;
  }

  .chain-board {
    flex-direction: column;
  }

  .chain-relations {
    min-width: 0;
  }

  .password-row {
    flex-direction: column;
    align-items: stretch;
  }

  .admin-filters .el-input,
  .admin-filters .el-select {
    width: 100%;
  }

}

.local-tag {
  display: inline-block;
  width: fit-content;
  margin-top: 5px;
  padding: 1px 7px;
  border-radius: 6px;
  background: #fbf0d4;
  color: #8c6414;
  font-size: 11px;
  font-style: normal;
}
.local-tag.modified {
  background: #f6e7dc;
  color: #985027;
}
.extract-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin: 0 0 10px;
}
.extract-hint {
  color: var(--heritage-muted);
  font-size: 12px;
  line-height: 1.6;
}
.extract-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  align-items: center;
  margin-bottom: 12px;
  padding: 10px 12px;
  border: 1px solid #e5dccb;
  border-radius: 10px;
  background: #fbf8f1;
}
.extract-chip {
  padding: 3px 8px;
  border-radius: 999px;
  background: #eaf2ed;
  color: var(--heritage-primary-dark);
  font-size: 12px;
}

</style>
