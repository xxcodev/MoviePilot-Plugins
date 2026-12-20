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
      <div v-if="error" class="note danger">{{ error }} <button type="button" @click="load">重试</button></div>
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
      <div class="sticky line wrap">
        <p class="sub grow">更改启用状态、预演模式或监控规则会清空待删除队列。</p>
        <button class="action" type="button" @click="emit('switch')">查看数据</button>
        <button class="action primary" type="submit" :disabled="!state"><Save :size="16" />保存设置</button>
      </div>
    </form>
  </Shell>
</template>
<style scoped>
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
