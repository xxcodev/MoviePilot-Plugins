<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Tv, ListTodo, History, Settings2, RefreshCw, Cable, CircleCheck, Clock3 } from 'lucide-vue-next'
import { client, errorMessage, type Host, type Status } from './host'
import Shell from './Shell.vue'
import Cleanup from './Cleanup.vue'
defineOptions({ inheritAttrs: false })
const props = withDefaults(defineProps<Host & { show_switch?: boolean }>(), { show_switch: true })
const emit = defineEmits(['close', 'switch', 'layout', 'action'])
const call = client(props)
const status = ref<Status>()
const tab = ref('清理已看')
const tabs = [
  { name: '清理已看', icon: Tv },
  { name: '待删除', icon: ListTodo },
  { name: '历史记录', icon: History },
]
const busy = ref(false)
const running = ref(false)
const error = ref('')
const message = ref('')
const limit = ref(30)

async function refresh(action = '', body = {}) {
  if (busy.value) return
  busy.value = true
  error.value = message.value = ''
  try {
    if (action === 'test') {
      const checks = await call<{ server: string; success: boolean }[]>('test', {})
      message.value = checks.map((c) => c.server + (c.success ? ' 已连接' : ' 连接失败')).join(' · ')
    } else if (action) {
      await call(action, body)
      message.value = action === 'run' ? '已检查播放会话与到期任务' : '已取消该任务，下次达标后重新计时'
    }
    status.value = await call<Status>('status')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
function switchTab(name: string) {
  tab.value = name
  if (name !== '清理已看') refresh()
}
onMounted(() => {
  emit('layout', { maxWidth: '58rem' })
  refresh()
})
</script>
<template>
  <Shell
    title="播放后自动删除"
    :busy="running"
    @close="emit('close')"
    :mode="!status ? '' : !status.enabled ? '已停用' : status.dry_run ? '预演模式' : '真实删除'"
    :live="status?.enabled && !status?.dry_run"
  >
    <template #tools>
      <button
        v-if="show_switch !== false"
        class="icon"
        title="设置"
        aria-label="设置"
        :disabled="running"
        @click="emit('switch')"
      >
        <Settings2 />
      </button>
    </template>
    <div class="stack">
      <nav class="line">
        <button
          v-for="t in tabs"
          :key="t.name"
          class="line"
          :class="{ current: tab === t.name }"
          :aria-pressed="tab === t.name"
          :disabled="running || busy"
          @click="switchTab(t.name)"
        >
          <component :is="t.icon" :size="16" />{{ t.name }}
          <b v-if="t.name === '待删除' && status?.queue.length">{{ status.queue.length }}</b>
        </button>
      </nav>
      <div v-if="error" class="note danger line" role="alert">
        <span class="grow">{{ error }}</span
        ><button @click="refresh()">刷新</button>
      </div>
      <p v-if="message" class="note safe" role="status">{{ message }}</p>
      <div v-if="!status && busy" class="empty">正在读取插件状态…</div>
      <template v-if="status">
        <div v-if="!status.enabled" class="note tint">插件未启用，仅可查看。请先在设置中启用插件。</div>
        <Cleanup
          v-show="tab === '清理已看'"
          :api="api"
          :plugin-id="pluginId"
          :status="status"
          @running="running = $event"
          @done="refresh()"
        />
        <template v-if="tab === '待删除'">
          <div class="panel stack">
            <div class="line wrap">
              <div class="grow">
                <h3>自动清理 · {{ status.percent }}% 后停止播放</h3>
                <p class="sub">
                  等待 {{ status.delay }} 分钟，重播自动取消 · 正在跟踪 {{ status.active }} 个会话
                </p>
              </div>
              <button class="action" :disabled="busy" @click="refresh('test')">
                <Cable :size="16" />测试连接
              </button>
              <button class="action" :disabled="busy || !status.enabled" @click="refresh('run')">
                <RefreshCw :size="15" />立即检查
              </button>
            </div>
            <small
              >{{ status.last_check || '等待首次检查'
              }}{{ status.dry_run ? '' : ' · 立即检查会执行已到期的删除任务' }}</small
            >
          </div>
          <div v-if="!status.queue.length" class="empty"><CircleCheck />当前没有待删除的媒体</div>
          <div v-else class="scroll">
            <div v-for="item in status.queue" :key="item.key" class="line rowitem">
              <Clock3 :size="17" />
              <div class="grow">
                <strong>{{ item.title }}</strong>
                <p class="sub">{{ item.server }} · {{ item.percent }}% · {{ item.due }} 到期</p>
                <p v-for="path in item.targets" :key="path" class="sub">源文件 · {{ path }}</p>
              </div>
              <button class="action" :disabled="busy" @click="refresh('cancel', { key: item.key })">
                取消删除
              </button>
            </div>
          </div>
        </template>
        <template v-if="tab === '历史记录'">
          <div class="line">
            <span class="grow sub">最近 {{ status.records.length }} 条记录</span>
            <button class="action" :disabled="busy" @click="refresh()"><RefreshCw :size="14" />刷新</button>
          </div>
          <div v-if="!status.records.length" class="empty"><History />暂无记录，预演结果也会显示在这里</div>
          <div v-else class="scroll">
            <div v-for="(r, i) in status.records.slice(0, limit)" :key="i" class="line rowitem">
              <span class="tag" :class="{ safe: r.status === '已执行', tint: r.status === '预演', danger: r.status === '部分完成' }">{{
                r.status === 'cancelled' ? '已取消' : r.status
              }}</span>
              <div class="grow">
                <strong>{{ r.title }}</strong>
                <p class="sub">{{ r.time }} · {{ r.server }} · {{ r.reason }}</p>
              </div>
            </div>
            <button v-if="limit < status.records.length" class="action" @click="limit += 30">显示更多</button>
          </div>
        </template>
      </template>
    </div>
  </Shell>
</template>
<style scoped>
.ar-ui nav {
  background: var(--soft);
  border-radius: 12px;
  padding: 4px;
  gap: 2px;
}
.ar-ui nav button {
  flex: 1;
  justify-content: center;
  padding: 9px 2px;
  color: var(--muted);
  font-weight: 600;
  border-radius: 9px;
  gap: 6px;
}
.ar-ui nav .current {
  background: var(--surface);
  color: var(--accent);
  box-shadow: 0 2px 6px #23205b10;
}
.ar-ui nav b {
  color: var(--accent);
  font-size: 12px;
}
@container (max-width: 410px) {
  .ar-ui nav button {
    font-size: 13px;
    gap: 4px;
  }
  .ar-ui nav svg {
    display: none;
  }
}
</style>
