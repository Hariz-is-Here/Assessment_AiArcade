<script setup lang="ts">
defineProps<{ tabs: { id: string, label: string, badge?: string | number }[], label: string }>()
const current = defineModel<string>({ required: true })
</script>

<template>
  <div class="panel side-panel">
    <div class="side-tabs" role="tablist" :aria-label="label">
      <button
        v-for="tab in tabs" :id="`tab-${tab.id}`" :key="tab.id" type="button" role="tab" class="side-tab" :class="{ on: current === tab.id }"
        :aria-selected="current === tab.id" :aria-controls="`pane-${tab.id}`" @click="current = tab.id"
      >
        {{ tab.label }}<span v-if="tab.badge" class="badge">{{ tab.badge }}</span>
      </button>
    </div>
    <div :id="`pane-${current}`" class="tab-body" role="tabpanel" :aria-labelledby="`tab-${current}`">
      <slot :name="current" />
    </div>
  </div>
</template>
