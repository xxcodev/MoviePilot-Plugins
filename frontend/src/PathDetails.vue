<script setup lang="ts">
import { ref } from 'vue'
import { ChevronDown, Cloud, FolderOpen, FileVideo, HardDrive } from 'lucide-vue-next'
import { client, errorMessage, type Host } from './host'

interface Locations {
  items: { label: string; path: string }[]
  warnings: string[]
}
const props = defineProps<
  Host & {
    server: string
    user: string
    series: string
    source: string
    episode?: string
    snapshot?: Locations
  }
>()
const expanded = ref(false)
const loading = ref(false)
const error = ref('')
const data = ref<Locations>()
const call = client(props)
function linked() {
  return (
    data.value &&
    !data.value.warnings.length &&
    data.value.items.some((item) => ['下载源文件', '原始 STRM'].includes(item.label))
  )
}
async function toggle() {
  expanded.value = !expanded.value
  if (!expanded.value || loading.value || data.value) return
  if (props.snapshot) {
    data.value = props.snapshot
    return
  }
  loading.value = true
  error.value = ''
  try {
    const { server, user, series, source, episode } = props
    data.value = await call<Locations>('emby/locations', { server, user, series, source, episode })
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
</script>
<template>
  <div>
    <div class="line">
      <slot :linked="!!linked()" />
      <button type="button" class="line reveal" :aria-expanded="expanded" @click="toggle">
        <FolderOpen v-if="!episode" :size="15" />
        {{ expanded ? '收起' : '查看' }}{{ episode ? '路径' : '目录' }}
        <ChevronDown :size="14" />
      </button>
    </div>
    <div v-if="expanded" class="locations" aria-live="polite">
      <small v-if="loading">正在核对文件位置…</small>
      <small v-if="error">{{ error }}，收起后可重试。</small>
      <div v-for="item in data?.items" :key="item.label + item.path" class="path">
        <small class="line">
          <Cloud v-if="item.label === '网盘源视频'" :size="15" />
          <HardDrive v-else-if="item.label === '下载源文件'" :size="15" />
          <FileVideo v-else-if="item.label === '原始 STRM'" :size="15" />
          <FolderOpen v-else :size="15" />
          {{ item.label }}
        </small>
        <span>{{ item.path }}</span>
      </div>
      <small v-for="warning in data?.warnings" :key="warning">{{ warning }}</small>
    </div>
  </div>
</template>
<style scoped>
.ar-ui .reveal {
  flex: none;
  font-size: 13px;
  gap: 4px;
  min-height: 38px;
  color: var(--accent);
}
.reveal[aria-expanded='true'] svg:last-child {
  transform: rotate(180deg);
}
.locations {
  display: grid;
  gap: 8px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--line);
}
.path {
  display: grid;
  grid-template-columns: 114px minmax(0, 1fr);
  align-items: start;
  font:
    12.5px/1.55 ui-monospace,
    monospace;
  user-select: text;
}
.path small {
  font-family: system-ui, sans-serif;
}
.path svg {
  color: var(--accent);
}
.path:last-child svg {
  color: var(--green);
}
@container (max-width: 510px) {
  .path {
    grid-template-columns: minmax(0, 1fr);
    gap: 2px;
  }
  .ar-ui .reveal {
    font-size: 12px;
    min-height: 44px;
  }
  .reveal svg:first-child:not(:last-child) {
    display: none;
  }
}
</style>
