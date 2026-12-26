<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
  Tv,
  ShieldCheck,
  Trash2,
  ListChecks,
  CircleCheck,
  AlertTriangle,
} from 'lucide-vue-next'
import { client, errorMessage, type Host, type Status } from './host'

interface User {
  id: string
  name: string
}
interface Show extends User {
  year: number | null
}
interface Catalog {
  items: Show[]
  total: number | null
  more: boolean
}
interface Episode extends User {
  targets?: string[]
  source: string
  format: string
  code: string
  season: number | null
  date: string
  reason: string
}
interface Preview {
  ticket: string
  mode: 'preview' | 'delete'
  title: string
  rows: Episode[]
  total: number
  unknown: number
  ignored: number
  sources: { id: string; count: number; formats: string[] }[]
}
interface Result {
  status: string
  reason: string
}

const props = defineProps<Host & { status: Status }>()
const emit = defineEmits(['running', 'done'])
const call = client(props)
const server = ref(''),
  user = ref(''),
  query = ref(''),
  error = ref('')
const users = ref<User[]>([])
const catalog = ref<Catalog>()
const start = ref(0)
const show = ref<Show>()
const preview = ref<Preview>()
const source = ref('')
const season = ref('all')
const selected = ref<string[]>([])
const loading = ref(false),
  running = ref(false),
  stopped = ref(false),
  confirm = ref(false)
const results = ref<Record<string, Result>>({})
const userName = computed(() => users.value.find((u) => u.id === user.value)?.name)
const dry = computed(() => preview.value?.mode === 'preview')
const currentSource = computed(() => preview.value?.sources.find((s) => s.id === source.value))
const episodes = computed(() => preview.value?.rows.filter((r) => r.source === source.value) ?? [])
const seasons = computed(() => [...new Set(episodes.value.map((r) => r.season))])
const visible = computed(() =>
  episodes.value.filter((r) => season.value === 'all' || String(r.season) === season.value),
)
const choices = computed(() => visible.value.filter((r) => !r.reason).map((r) => r.id))
const completed = computed(() => Object.keys(results.value).length)
const partial = computed(() => Object.values(results.value).filter((r) => r.status === '部分完成').length)
const skipped = computed(() => Object.values(results.value).filter((r) => r.status === '已跳过').length)
const step = computed(() => (running.value || completed.value ? 3 : preview.value ? 2 : 1))
const checkedRows = computed(() => visible.value.filter((r) => selected.value.includes(r.id)))
let timer: ReturnType<typeof setTimeout>
let request = 0
onBeforeUnmount(() => {
  clearTimeout(timer)
  request++
  stopped.value = true
})

async function load<T>(task: Promise<T>, apply: (data: T) => void) {
  const id = ++request
  error.value = ''
  loading.value = true
  try {
    const data = await task
    if (id === request) apply(data)
  } catch (e) {
    if (id === request) error.value = errorMessage(e)
  } finally {
    if (id === request) loading.value = false
  }
}
function resetPreview() {
  preview.value = undefined
  source.value = ''
  selected.value = []
  season.value = 'all'
  confirm.value = false
  results.value = {}
  error.value = ''
}
function changeServer() {
  clearTimeout(timer)
  resetPreview()
  users.value = []
  user.value = query.value = ''
  catalog.value = undefined
  if (!server.value) return
  load(call<User[]>('emby/users', undefined, { server: server.value }), (data) => {
    users.value = data
    if (!data.length) error.value = '没有可用的 Emby 用户，请检查 API Key 权限。'
    if (data.length === 1) {
      user.value = data[0].id
      search()
    }
  })
}
function changeUser() {
  query.value = ''
  search()
}
function search(offset = 0) {
  clearTimeout(timer)
  catalog.value = undefined
  start.value = offset
  if (!user.value) return
  load(
    call<Catalog>('emby/series', { server: server.value, user: user.value, query: query.value, start: offset }),
    (data) => (catalog.value = data),
  )
}
function debounce() {
  clearTimeout(timer)
  request++
  catalog.value = undefined
  loading.value = true
  timer = setTimeout(() => search(), 350)
}
function selectSeason() {
  selected.value = choices.value.slice()
  confirm.value = false
}
function selectSource(id: string) {
  if (source.value === id) return
  source.value = id
  season.value = 'all'
  selectSeason()
}
function openShow(item: Show) {
  resetPreview()
  show.value = item
  load(call<Preview>('emby/preview', { server: server.value, user: user.value, series: item.id }), (data) => {
    preview.value = data
    if (data.sources.some((s) => s.id === item.id)) selectSource(item.id)
  })
}
function retry() {
  if (show.value && !preview.value) openShow(show.value)
  else if (user.value) search()
  else changeServer()
}
function back() {
  resetPreview()
  show.value = undefined
}
async function execute() {
  const plan = preview.value
  if (!plan || !confirm.value || running.value || !selected.value.length || completed.value) return
  const batch = selected.value.slice()
  confirm.value = false
  stopped.value = false
  running.value = true
  emit('running', true)
  try {
    for (const episode of batch) {
      if (stopped.value) break
      results.value[episode] = await call<Result>('emby/execute', {
        ticket: plan.ticket,
        episode,
        mode: plan.mode,
      })
      if (results.value[episode].status === '部分完成') {
        error.value = '源文件清理未完成，已停止后续请求。请核对下方结果和挂载权限。'
        break
      }
    }
  } catch (e) {
    error.value = errorMessage(e) + '。已停止后续请求，请核实当前单集状态后重新预览。'
  } finally {
    running.value = false
    emit('running', false)
    emit('done')
  }
}
onMounted(() => {
  server.value = props.status.emby[0] || ''
  changeServer()
})
watch(
  () => [props.status.enabled, props.status.dry_run, props.status.emby.join('|')],
  (v, old) => {
    if (!running.value && v.some((x, i) => x !== old[i])) {
      server.value = props.status.emby[0] || ''
      show.value = undefined
      changeServer()
    }
  },
)
</script>
<template>
  <section class="stack">
    <div class="line steps">
      <template v-for="(label, index) in ['选择剧目', '核对单集', '处理结果']" :key="label">
        <i v-if="index"></i
        ><span class="line" :class="{ at: step >= index + 1 }"
          ><b>{{ index + 1 }}</b
          >{{ label }}</span
        >
      </template>
    </div>
    <div v-if="!status.emby.length" class="empty">
      <Tv />未找到 Emby。请在 MoviePilot 中启用 Emby，并检查插件的服务器范围。
    </div>
    <template v-else-if="!show">
      <div class="inputs">
        <label class="field"
          >Emby 服务器
          <select v-model="server" @change="changeServer">
            <option v-for="s in status.emby" :key="s">{{ s }}</option>
          </select>
        </label>
        <label class="field"
          >按此用户的已看记录
          <select v-model="user" :disabled="!users.length" @change="changeUser">
            <option disabled value="">选择用户</option>
            <option v-for="u in users" :key="u.id" :value="u.id">{{ u.name }}</option>
          </select>
        </label>
        <label class="field search"
          >查找剧目
          <span
            ><Search :size="16" /><input
              v-model="query"
              type="search"
              placeholder="输入剧名"
              maxlength="120"
              :disabled="!user"
              @input="debounce"
              @keydown.enter.prevent="search()"
          /></span>
        </label>
      </div>
      <div v-if="!loading && !user && !error" class="empty"><Tv />选择一个 Emby 用户，加载该用户可见的剧目</div>
      <template v-if="catalog">
        <div class="line">
          <span class="grow sub"
            >电视剧 {{ catalog.total == null ? '' : ' · ' + catalog.total + ' 部' }}　选择剧目查看已看单集</span
          >
          <button class="icon" aria-label="刷新剧目" @click="search(start)"><RefreshCw /></button>
        </div>
        <div v-if="catalog.items.length" class="shows scroll">
          <button v-for="s in catalog.items" :key="s.id" class="line show" @click="openShow(s)">
            <span class="monogram">{{ Array.from(s.name)[0] }}</span>
            <span class="grow"
              ><strong>{{ s.name }}</strong
              ><small>{{ s.year || '年份未知' }} · ID {{ s.id }}</small></span
            >
            <ChevronRight :size="16" />
          </button>
        </div>
        <div v-else class="empty"><Search />没有匹配剧目，请更换关键词或用户</div>
        <div v-if="catalog.more || start" class="line pages">
          <button class="icon" :disabled="!start" aria-label="上一页" @click="search(Math.max(0, start - 24))">
            <ChevronLeft />
          </button>
          <small>第 {{ Math.floor(start / 24) + 1 }} 页</small>
          <button class="icon" :disabled="!catalog.more" aria-label="下一页" @click="search(start + 24)">
            <ChevronRight />
          </button>
        </div>
      </template>
      <p class="sub line">
        <ShieldCheck :size="16" />只读取已看标记，点击剧目不会删除文件。永久保留名单仍然生效。
      </p>
    </template>
    <template v-else>
      <div class="line">
        <button class="icon" aria-label="返回选剧" :disabled="running || loading" @click="back">
          <ArrowLeft />
        </button>
        <div class="grow">
          <h3>{{ preview?.title || show.name }}</h3>
          <p class="sub">{{ server }} · {{ userName }} · ID {{ currentSource?.id || show.id }}</p>
        </div>
        <button v-if="preview && !running" class="action" @click="openShow(show)">
          <RefreshCw :size="14" />重新预览
        </button>
      </div>
      <template v-if="preview">
        <div
          v-if="
            preview.sources.length > 1 ||
            (preview.sources.length && !preview.sources.some((s) => s.id === show?.id))
          "
          class="stack sources"
        >
          <p class="sub">Emby 合并了多个来源。每次只处理一个来源，切换后请重新核对。</p>
          <div class="line wrap">
            <button
              v-for="s in preview.sources"
              :key="s.id"
              class="action"
              :aria-pressed="source === s.id"
              :class="{ tint: source === s.id }"
              :disabled="confirm || step === 3"
              @click="selectSource(s.id)"
            >
              {{ s.formats.join(' / ') }} · ID {{ s.id }} · {{ s.count }} 集
            </button>
          </div>
        </div>
        <p v-if="preview.ignored" class="note tint">已排除 {{ preview.ignored }} 条无法核实剧目归属的记录。</p>
        <div v-if="step === 2 && currentSource" class="stats">
          <div>
            当前来源<b>{{ currentSource.count }}</b>
          </div>
          <div>
            标为已看<b>{{ episodes.length }}</b>
          </div>
          <div>
            已选单集<b>{{ selected.length }}</b>
          </div>
        </div>
        <p v-if="preview.unknown" class="sub">有 {{ preview.unknown }} 集无法读取已看标记，已排除。</p>
        <div v-if="step === 3" class="note tint stack" role="status">
          <div class="line wrap">
            <CircleCheck v-if="!running" :size="18" />
            <strong
              >{{ running ? '正在处理' : completed === selected.length ? '处理完成' : '已停止' }} ·
              {{ completed }} / {{ selected.length }}</strong
            >
            <span class="grow"
              >{{ dry ? '预演' : '已删除' }} {{ completed - skipped - partial }} 集 · 跳过 {{ skipped }} 集<template v-if="partial"> · 部分完成 {{ partial }} 集</template></span
            >
            <button v-if="running" class="action" :disabled="stopped" @click="stopped = true">
              {{ stopped ? '正在停止' : '停止后续处理' }}
            </button>
          </div>
          <progress :value="completed" :max="selected.length"></progress>
        </div>
        <p v-if="step === 2 && checkedRows.some((r) => r.targets?.length)" class="note" :class="dry ? 'safe' : 'danger'">
          {{ dry ? '预演不删除文件。' : '将同步删除下方列出的源文件。' }}请核对下载原件和网盘视频路径。
        </p>
        <p v-else-if="step === 2 && checkedRows.some((r) => r.format === 'STRM')" class="sub">
          STRM 是播放指针，删除它不一定会清理云端源文件。
        </p>
        <div v-if="!currentSource" class="empty">
          <ListChecks />{{ preview.sources.length ? '请选择一个已核实的来源' : '当前没有可核实的单集' }}
        </div>
        <div v-else-if="!episodes.length" class="empty">
          <ListChecks />该用户在这个来源中没有可确认的已看单集
        </div>
        <template v-else>
          <div v-if="step === 2 && !confirm" class="line wrap">
            <label class="line grow"
              ><input
                type="checkbox"
                :checked="!!choices.length && selected.length === choices.length"
                :indeterminate="selected.length > 0 && selected.length < choices.length"
                :disabled="!choices.length"
                @change="selected = selected.length === choices.length ? [] : choices.slice()"
              />全选可清理项</label
            >
            <select v-model="season" class="season" aria-label="筛选季" @change="selectSeason">
              <option value="all">全部季</option>
              <option v-for="s in seasons" :key="String(s)" :value="String(s)">
                {{ s === null ? '未知季' : s === 0 ? '特别篇' : '第 ' + s + ' 季' }}
              </option>
            </select>
          </div>
          <div class="scroll episodes">
            <label v-for="r in confirm || step === 3 ? checkedRows : visible" :key="r.id" class="line rowitem">
              <input
                v-if="!confirm && step === 2"
                v-model="selected"
                type="checkbox"
                :value="r.id"
                :disabled="!!r.reason"
              />
              <b class="code">{{ r.code }}</b>
              <span class="grow"
                >{{ r.name }}<small>{{ r.format }} · ID {{ r.source }}</small
                ><small v-for="path in r.targets" :key="path">源文件 · {{ path }}</small
                ><small v-if="r.reason">{{ r.reason }}</small
                ><small v-if="results[r.id]">{{ results[r.id].reason }}</small></span
              >
              <span
                v-if="step === 3"
                class="tag"
                :class="{ safe: ['预演', '已执行'].includes(results[r.id]?.status), danger: results[r.id]?.status === '部分完成' }"
                >{{ results[r.id]?.status || '未处理' }}</span
              >
              <span v-else-if="r.reason" class="tag">跳过</span
              ><small v-else>{{ r.date }}</small>
            </label>
          </div>
          <div v-if="step === 2 && !error" class="sticky stack">
            <div v-if="confirm" class="note" :class="dry ? 'safe' : 'danger'" role="alert">
              <strong class="line"
                ><AlertTriangle :size="17" />{{ dry ? '确认预演' : '确认立即删除' }}《{{ preview.title }}》的
                {{ selected.length }} 集？</strong
              >
              {{
                dry
                  ? '仅记录模拟结果，文件、媒体库和原有队列保持不变。'
                  : '依据 ' + userName + ' 的已看标记，立即删除共享文件和媒体库条目，影响所有用户，无法撤销。'
              }}
            </div>
            <div class="line wrap">
              <p class="grow sub">
                {{ dry ? '预演不会删除文件。' : '将立即处理，跳过自动等待时间。'
                }}{{ confirm ? '' : '手动选剧独立于自动监控范围。' }}
              </p>
              <button v-if="confirm" class="action" @click="confirm = false">返回核对</button>
              <button
                class="action"
                :class="dry ? 'primary' : 'remove'"
                :disabled="!selected.length || !status.enabled"
                @click="confirm ? execute() : (confirm = true)"
              >
                <ShieldCheck v-if="dry" :size="16" /><Trash2 v-else :size="16" />
                {{ confirm ? (dry ? '确认预演' : '确认立即删除') : dry ? '预演清理' : '立即删除' }}
                {{ selected.length }} 集
              </button>
            </div>
          </div>
        </template>
      </template>
    </template>
    <div v-if="loading" class="empty" role="status">正在读取 Emby…</div>
    <div v-if="error" class="note danger line" role="alert">
      <span class="grow">{{ error }}</span>
      <button v-if="!preview" class="action" @click="retry()">重试</button>
    </div>
  </section>
</template>
<style scoped>
.ar-ui .sources {
  gap: 7px;
}
.ar-ui .sources .action[aria-pressed='true'] {
  border-color: var(--accent);
  color: var(--accent);
  opacity: 1;
}
.ar-ui .steps {
  justify-content: center;
  font-size: 13px;
  padding: 3px 0;
  color: var(--muted);
}
.steps i {
  height: 1px;
  background: var(--line);
  flex: 1;
  max-width: 58px;
}
.steps b {
  border-radius: 50%;
  width: 21px;
  text-align: center;
  line-height: 21px;
  background: var(--soft);
  font-size: 12px;
}
.steps .at {
  color: var(--accent);
  font-weight: 600;
}
.at b {
  background: var(--violet);
  color: white;
}
.inputs,
.shows,
.stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.inputs {
  grid-template-columns: 1fr 1fr 1.4fr;
}
.search span {
  position: relative;
}
.search svg {
  position: absolute;
  top: 12px;
  left: 11px;
  color: var(--muted);
}
.ar-ui .search input[type='search'] {
  padding-left: 34px;
}
.ar-ui .shows {
  gap: 9px;
  max-height: 39vh;
}
.ar-ui .show {
  text-align: left;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 13px 11px;
}
.ar-ui .show:hover,
.ar-ui .show:focus-visible {
  border-color: var(--accent);
  background: var(--tint);
  outline-offset: -2px;
}
.show small,
.rowitem small {
  display: block;
  font-size: 11px;
}
.show strong,
.show small {
  display: block;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.show svg {
  color: var(--muted);
}
.monogram {
  border-radius: 8px;
  background: var(--tint);
  color: var(--accent);
  font-size: 19px;
  text-align: center;
  width: 37px;
  line-height: 45px;
  font-weight: 600;
}
.show:nth-child(4n + 2) .monogram {
  background: #15b6981a;
  color: var(--green);
}
.show:nth-child(4n + 3) .monogram {
  background: #e59d2e1a;
  color: color-mix(in srgb, #e59d2e 70%, var(--ink));
}
.show:nth-child(4n) .monogram {
  background: #2888ff16;
  color: color-mix(in srgb, #2888ff 70%, var(--ink));
}
.pages {
  justify-content: center;
}
.stats div {
  padding: 12px 16px;
  background: var(--soft);
  border-radius: 11px;
  color: var(--muted);
  font-size: 12px;
}
.stats div:last-child {
  background: var(--tint);
  color: var(--accent);
}
.stats b {
  display: block;
  font-size: 22px;
  font-variant-numeric: tabular-nums;
}
.ar-ui .season {
  width: auto;
  padding: 6px 9px;
  font-size: 13px;
}
.episodes {
  max-height: 31vh;
}
.code {
  font:
    600 13px ui-monospace,
    monospace;
  color: var(--accent);
}
.rowitem .grow small {
  display: block;
  overflow-wrap: anywhere;
  white-space: normal;
}
.rowitem:has(input:checked) {
  background: var(--tint);
}
.rowitem:has(input:disabled) {
  color: var(--muted);
}
progress {
  accent-color: var(--violet);
  width: 100%;
  height: 6px;
}
@container (max-width:690px) {
  .shows,
  .inputs {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .search {
    grid-column: 1/-1;
  }
}
@container (max-width:460px) {
  .shows {
    grid-template-columns: minmax(0, 1fr);
  }
  .stats {
    gap: 6px;
  }
  .stats div {
    padding: 8px;
  }
  .ar-ui .steps,
  .ar-ui .steps span {
    font-size: 12px;
    gap: 4px;
  }
  .ar-ui .sticky .grow {
    flex-basis: 100%;
  }
  .ar-ui .rowitem {
    font-size: 13px;
  }
  .rowitem > small {
    display: none;
  }
}
</style>
