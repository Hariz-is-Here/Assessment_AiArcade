<script setup lang="ts">
const props = defineProps<{ game: string, compact?: boolean }>()
interface Row { rank: number, username: string, game_id: string, primary: number, secondary: number }
interface Board { game: string, rule: string, columns: [string, string], top: Row[], you: Row | null, players: number }

const board = ref<Board | null>(null)
const error = ref('')
const { me } = useAuth()

async function refresh() {
  error.value = ''
  try {
    board.value = await api<Board>(`/api/leaderboard/${props.game}`)
  } catch (failure: any) {
    error.value = failure.message
  }
}
onMounted(refresh)
defineExpose({ refresh })
const rows = computed(() => (board.value?.top ?? []).slice(0, props.compact ? 5 : 10))
const youOutside = computed(() => board.value?.you && !rows.value.some(row => row.game_id === board.value?.you?.game_id))
</script>

<template>
  <div>
    <div v-if="error" class="banner error">{{ error }}</div>
    <template v-else-if="board">
      <p class="hint" style="margin-top: 0">{{ board.rule }}</p>
      <p v-if="!rows.length" class="muted">No finished games yet. Be the first on the board.</p>
      <table v-else class="board">
        <thead><tr><th>#</th><th>Player</th><th class="num">{{ board.columns[0] }}</th><th class="num">{{ board.columns[1] }}</th></tr></thead>
        <tbody>
          <tr v-for="row in rows" :key="row.game_id" :class="[`rank-${row.rank}`, { me: row.game_id === me?.game_id }]">
            <td>{{ row.rank }}</td>
            <td class="player"><span class="name">{{ row.username }}</span><span class="tag">{{ row.game_id }}</span></td>
            <td class="num">{{ row.primary }}</td>
            <td class="num">{{ row.secondary }}</td>
          </tr>
          <tr v-if="youOutside && board.you" class="me">
            <td>{{ board.you.rank }}</td><td class="player"><span class="name">You</span><span class="tag">{{ board.you.game_id }}</span></td>
            <td class="num">{{ board.you.primary }}</td><td class="num">{{ board.you.secondary }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="!board.you" class="hint">Finish a game to get your own rank.</p>
    </template>
    <p v-else class="muted">Loading the board...</p>
  </div>
</template>
