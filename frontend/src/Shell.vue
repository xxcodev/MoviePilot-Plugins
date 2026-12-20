<script setup lang="ts">
import { X, Clapperboard } from 'lucide-vue-next'
defineProps<{ title: string; mode?: string; live?: boolean; busy?: boolean }>()
defineEmits(['close'])
</script>
<template>
  <div class="ar-ui">
    <header class="mast line">
      <span class="brand"><Clapperboard :size="23" /></span>
      <h2>{{ title }}</h2>
      <span v-if="mode" :class="['tag', live ? 'danger' : 'safe']">{{ mode }}</span>
      <span class="grow"></span>
      <slot name="tools" />
      <button class="icon" :disabled="busy" aria-label="关闭" title="关闭" @click="$emit('close')">
        <X />
      </button>
    </header>
    <slot />
  </div>
</template>
<style>
.ar-ui {
  --ink: rgb(var(--v-theme-on-surface, 40, 41, 63));
  --muted: rgba(var(--v-theme-on-surface, 40, 41, 63), 0.72);
  --surface: rgb(var(--v-theme-surface, 255, 255, 255));
  --line: rgba(var(--v-theme-on-surface, 40, 41, 63), 0.14);
  --soft: rgba(var(--v-theme-on-surface, 40, 41, 63), 0.045);
  --violet: #6351d4;
  --accent: color-mix(in srgb, #8066f6 72%, var(--ink));
  --tint: rgba(124, 96, 248, 0.09);
  --green: color-mix(in srgb, #00b487 65%, var(--ink));
  --red: color-mix(in srgb, #f14a54 83%, var(--ink));
  color: var(--ink);
  background: var(--surface);
  font:
    14px/1.55 system-ui,
    -apple-system,
    'PingFang SC',
    sans-serif;
  padding: 22px 26px;
  overflow-wrap: anywhere;
  container-type: inline-size;
}
.ar-ui * {
  box-sizing: border-box;
}
.ar-ui :is(h2, h3, p) {
  margin: 0;
  letter-spacing: 0;
  color: inherit;
}
.ar-ui h2 {
  font-size: 19px;
  font-weight: 700;
}
.ar-ui h3 {
  font-size: 16px;
  font-weight: 650;
}
.ar-ui small,
.ar-ui .sub {
  font-size: 12px;
  color: var(--muted);
}
.ar-ui .line,
.ar-ui .action,
.ar-ui .tag,
.ar-ui .icon,
.ar-ui .brand {
  display: flex;
  align-items: center;
  gap: 9px;
}
.ar-ui .wrap {
  flex-wrap: wrap;
}
.ar-ui .grow {
  flex: 1;
  min-width: 0;
}
.ar-ui .stack {
  display: grid;
  gap: 14px;
  grid-template-columns: minmax(0, 1fr);
}
.ar-ui .mast {
  margin-bottom: 18px;
  gap: 10px;
}
.ar-ui .brand,
.ar-ui .icon {
  justify-content: center;
  flex: none;
  width: 36px;
  height: 36px;
  border-radius: 11px;
}
.ar-ui .brand {
  background: linear-gradient(145deg, #9985fa, #5841c8);
  color: white;
  box-shadow: 0 4px 10px #6146bc29;
}
.ar-ui .icon {
  color: var(--muted);
}
.ar-ui .icon svg {
  width: 19px;
  height: 19px;
}
.ar-ui svg {
  flex: none;
  stroke-width: 1.8;
}
.ar-ui button,
.ar-ui input,
.ar-ui select,
.ar-ui textarea {
  font: inherit;
  letter-spacing: normal;
  color: inherit;
}
.ar-ui button {
  cursor: pointer;
  transition:
    background 0.16s,
    border-color 0.16s;
  line-height: 1.45;
}
.ar-ui button:disabled {
  opacity: 0.5;
  cursor: default;
}
.ar-ui :focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.ar-ui .action {
  min-height: 36px;
  padding: 7px 13px;
  border-radius: 9px;
  justify-content: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  border: 1px solid var(--line);
}
.ar-ui .icon:hover,
.ar-ui .action:not(:disabled):hover {
  background: var(--tint);
  color: var(--accent);
  border-color: var(--accent);
}
.ar-ui .action.primary {
  background: var(--violet);
  color: white;
  border-color: transparent;
}
.ar-ui .action.remove {
  background: #c43041;
  color: white;
  border-color: transparent;
}
.ar-ui .action:is(.primary, .remove):not(:disabled):hover {
  color: white;
  background: #493ba7;
}
.ar-ui .action.remove:not(:disabled):hover {
  background: #a72535;
}
.ar-ui .tag {
  padding: 3px 9px;
  border-radius: 8px;
  font-size: 12px;
  white-space: nowrap;
  background: var(--soft);
}
.ar-ui .safe {
  background: rgba(0, 181, 141, 0.1);
  color: var(--green);
}
.ar-ui .danger {
  background: rgba(251, 81, 91, 0.1);
  color: var(--red);
}
.ar-ui .note {
  padding: 11px 14px;
  border-radius: 10px;
  font-size: 13px;
}
.ar-ui .tint {
  background: var(--tint);
  color: var(--accent);
}
.ar-ui .panel {
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 16px;
}
.ar-ui .field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  min-width: 0;
}
.ar-ui select,
.ar-ui input:not([type='checkbox']),
.ar-ui textarea {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 9px;
  min-width: 0;
  width: 100%;
  padding: 9px 11px;
  line-height: 1.5;
  appearance: auto;
}
.ar-ui textarea {
  resize: vertical;
}
.ar-ui input[type='checkbox'] {
  appearance: auto;
  accent-color: var(--violet);
  width: 17px;
  height: 17px;
  flex: none;
  cursor: pointer;
}
.ar-ui .empty {
  padding: 38px 16px;
  color: var(--muted);
  text-align: center;
  border: 1px dashed var(--line);
  border-radius: 14px;
}
.ar-ui .empty svg {
  display: block;
  margin: 0 auto 12px;
  color: var(--accent);
  height: 32px;
  width: 32px;
}
.ar-ui .scroll {
  max-height: 42vh;
  overflow: auto;
  overscroll-behavior: contain;
}
.ar-ui .rowitem {
  padding: 11px 8px;
  border-bottom: 1px solid var(--line);
}
.ar-ui .rowitem:last-child {
  border: none;
}
.ar-ui .sticky {
  position: sticky;
  bottom: 0;
  background: var(--surface);
  border-top: 1px solid var(--line);
  padding: 12px 0;
  z-index: 1;
}
@media (max-width: 650px) {
  .ar-ui {
    padding: 16px;
  }
  .ar-ui h2 {
    font-size: 16px;
  }
  .ar-ui .mast {
    gap: 6px;
  }
  .ar-ui .icon {
    width: 30px;
  }
  .ar-ui .panel {
    padding: 12px;
  }
}
</style>
