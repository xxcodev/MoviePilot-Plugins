<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { Save, ShieldCheck, MonitorPlay, Timer, ListFilter } from 'lucide-vue-next'
import Shell from './Shell.vue'
import { client, errorMessage, type Host, type Status } from './host'
defineOptions({ inheritAttrs: false })
interface Config {
  servers: string[]
  enabled: boolean
  dry_run: boolean
  sync_sources: boolean
  source_maps: string
  openlist_prefix: string
  openlist_mount: string
  notify: boolean
  watch_percent: number
  delay_minutes: number
  poll_seconds: number
  media_types: string[]
  scope: string
  include_titles: string
  exclude_titles: string
}
const props = defineProps<Host & { initialConfig: Partial<Config> }>()
const emit = defineEmits(['save', 'layout', 'close', 'switch'])
const state = ref<Status>(),
  error = ref('')
const c = ref<Config>({
  enabled: false,
  dry_run: true,
  servers: [],
  sync_sources: false,
  source_maps: '',
  openlist_prefix: '',
  openlist_mount: '',
  notify: false,
  watch_percent: 90,
  delay_minutes: 1440,
  poll_seconds: 30,
  media_types: ['movie', 'episode'],
  scope: 'all',
  include_titles: '',
  exclude_titles: '',
  ...JSON.parse(JSON.stringify(props.initialConfig || {})),
})
for (const k of ['servers', 'media_types'] as const) {
  if (!Array.isArray(c.value[k]))
    c.value[k] = String(c.value[k] || '')
      .split(/[,\n]/)
      .map((s) => s.trim())
      .filter(Boolean)
}
for (const k of ['exclude_titles', 'include_titles'] as const) {
  const v = c.value[k]
  if (Array.isArray(v)) c.value[k] = v.join('\n')
}
const options = computed(() => {
  const loaded = state.value?.options || []
  return [
    ...loaded,
    ...c.value.servers
      .filter((s) => !loaded.some((o) => o.value === s))
      .map((value) => ({ value, title: value + '（不可用）' })),
  ]
})
function fillPaths() {
  c.value.source_maps = [
    '/library/资源库/file/电影|/library/下载/file/movie',
    '/library/资源库/file/电视剧|/library/下载/file/tv',
    '/library/资源库/strm|/library/下载/strm/QuarkStrm',
  ].join('\n')
  c.value.openlist_mount ||= '/NetDisk/夸克网盘/MediaLibrary'
}
const delay = computed(() =>
  c.value.delay_minutes % 60 === 0 && c.value.delay_minutes > 0
    ? c.value.delay_minutes / 60 + ' 小时'
    : c.value.delay_minutes + ' 分钟',
)
async function load() {
  try {
    state.value = await client(props)<Status>('status')
    error.value = ''
  } catch (e) {
    error.value = errorMessage(e)
  }
}
onMounted(() => {
  emit('layout', { maxWidth: '49rem' })
  load()
})
</script>
<template>
  <Shell title="清理设置" @close="emit('close')">
    <form class="stack" @submit.prevent="emit('save', { ...c })">
      <div v-if="error" class="note danger">
        {{ error }} <button type="button" @click="load">重试</button>
      </div>
      <div class="line wrap switches">
        <label class="line"><input type="checkbox" v-model="c.enabled" />启用插件</label>
        <label class="line"><input type="checkbox" v-model="c.dry_run" />预演模式</label>
        <label class="line"><input type="checkbox" v-model="c.notify" />自动任务通知</label>
      </div>
      <p class="line note" :class="c.dry_run ? 'safe' : 'danger'">
        <ShieldCheck :size="18" />
        {{
          c.dry_run
            ? '自动和手动清理都只写记录，不会删除文件。'
            : '真实删除会影响所有用户，无法撤销。任意用户播放达标都可能触发自动清理。'
        }}
      </p>
      <section class="panel stack">
        <h3 class="line"><MonitorPlay :size="18" />媒体服务器</h3>
        <div class="line wrap">
          <label v-for="s in options" :key="s.value" class="line"
            ><input type="checkbox" v-model="c.servers" :value="s.value" />{{ s.title }}</label
          >
          <span v-if="!options.length" class="sub">{{
            state ? '未找到服务器，请先在 MoviePilot 中添加 Emby 或 Jellyfin。' : '正在加载…'
          }}</span>
        </div>
        <small>留空使用全部已启用的服务器。手动选剧仅支持 Emby。</small>
      </section>
      <section class="panel stack">
        <h3 class="line"><Timer :size="18" />自动清理时间</h3>
        <div class="numbers">
          <label class="field"
            >播放进度 (%)<input v-model.number="c.watch_percent" type="number" required min="1" max="100"
          /></label>
          <label class="field"
            >延迟 (分钟)<input v-model.number="c.delay_minutes" type="number" required min="0" max="525600"
          /></label>
          <label class="field"
            >轮询 (秒)<input v-model.number="c.poll_seconds" type="number" required min="10" max="600"
          /></label>
        </div>
        <small>进度达到 {{ c.watch_percent }}% 并停止后等待 {{ delay }}，期间重播会取消任务。</small>
      </section>
      <section class="panel stack">
        <h3 class="line"><ListFilter :size="18" />自动监控范围</h3>
        <div class="line wrap">
          <label class="line"><input type="checkbox" value="movie" v-model="c.media_types" />电影</label>
          <label class="line"
            ><input type="checkbox" value="episode" v-model="c.media_types" />电视剧单集</label
          >
          <select v-model="c.scope" aria-label="自动监控范围">
            <option value="all">全部标题</option>
            <option value="include">只处理指定标题</option>
          </select>
        </div>
        <small v-if="!c.media_types.length">未选媒体类型，仅手动清理可用。</small>
        <label v-if="c.scope === 'include'" class="field"
          >指定标题<textarea
            v-model="c.include_titles"
            rows="3"
            placeholder="每行一个完整剧名、片名或 ID"
          ></textarea>
        </label>
        <label class="field"
          >永久保留（自动和手动均跳过）<textarea
            v-model="c.exclude_titles"
            rows="2"
            placeholder="每行一个标题、id:单集ID 或 series:剧目ID"
          ></textarea>
        </label>
        <small>同名剧建议使用 series:剧目ID。手动选剧独立于自动监控的类型和指定标题。</small>
      </section>
      <section class="panel stack">
        <h3>
          <label class="line"><input type="checkbox" v-model="c.sync_sources" />同步删除源文件</label>
        </h3>
        <small v-if="!c.sync_sources"
          >仅请求媒体服务器删除条目。可单独配置映射，供「查看目录」只读核对源文件。</small
        >
        <details :open="c.sync_sources" class="mapping">
          <summary>来源目录映射</summary>
          <div class="stack">
            <p v-if="c.sync_sources" class="note" :class="c.dry_run ? 'safe' : 'danger'">
              手动和自动清理均生效。真实删除会移除下载原件，影响做种。STRM
              还会删除挂载网盘中的视频和原始指针。
            </p>
            <small v-if="c.servers.length !== 1" class="danger"
              >请在上方只选一台服务器，才能核对来源映射。</small
            >
            <label class="field"
              >硬链接映射
              <textarea
                :required="c.sync_sources"
                v-model.trim="c.source_maps"
                rows="4"
                placeholder="资源库目录|下载目录"
              ></textarea>
            </label>
            <small
              >每行一组。容器路径不同时填「服务器资源库目录|MoviePilot 资源库目录|下载目录」。STRM
              的下载目录填生成器输出根目录。匹配失败会跳过整项。</small
            >
            <div v-if="!c.source_maps">
              <button class="action" type="button" @click="fillPaths">填入 /library 和夸克网盘示例</button>
            </div>
            <label class="field"
              >OpenList 直链前缀（仅 STRM）
              <input
                v-model.trim="c.openlist_prefix"
                type="url"
                :required="!!c.openlist_mount"
                placeholder="http://主机:5244/d/夸克网盘/MediaLibrary"
              />
            </label>
            <label class="field"
              >MoviePilot 挂载目录（同步删除需可写）
              <input
                v-model.trim="c.openlist_mount"
                :required="!!c.openlist_prefix"
                placeholder="/NetDisk/夸克网盘/MediaLibrary"
              />
            </label>
            <small>直链前缀不要包含签名或密钥。先预演并核对实际路径，确保视频没有被其他指针引用。</small>
          </div>
        </details>
      </section>
      <div class="sticky line wrap">
        <p class="sub grow">更改启用状态、预演模式、同步或监控规则会清空待删除队列。</p>
        <button class="action" type="button" @click="emit('switch')">查看数据</button>
        <button
          class="action primary"
          type="submit"
          :disabled="!state || (c.sync_sources && c.servers.length !== 1)"
        >
          <Save :size="16" />保存设置
        </button>
      </div>
    </form>
  </Shell>
</template>
<style scoped>
.mapping summary {
  color: var(--accent);
  cursor: pointer;
}
.mapping .stack {
  margin-top: 12px;
}
.ar-ui .switches {
  gap: 14px 24px;
}
.numbers {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.ar-ui select {
  margin-left: auto;
  width: auto;
  font-size: 13px;
}
.ar-ui h3 svg {
  color: var(--accent);
}
@container (max-width:480px) {
  .numbers {
    gap: 6px;
  }
  .ar-ui .field {
    font-size: 12px;
  }
  .ar-ui select {
    width: 100%;
  }
  .ar-ui .sticky p {
    flex-basis: 100%;
  }
}
</style>
