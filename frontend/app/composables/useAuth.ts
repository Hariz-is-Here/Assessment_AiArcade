export interface Player {
  username: string
  game_id: string
  email: string
  created_at: string
}

export interface SiteConfig {
  reset_enabled: boolean
  rules: { min_password: number, max_password: number, username_pattern: string, password_rules: string[] }
  games: string[]
}

export function useAuth() {
  const me = useState<Player | null>('me', () => null)
  const loaded = useState<boolean>('me-loaded', () => false)

  async function load(force = false) {
    if (loaded.value && !force) return me.value
    try {
      me.value = (await api<{ user: Player }>('/api/me')).user
    } catch {
      me.value = null
    }
    loaded.value = true
    return me.value
  }

  async function login(email: string, password: string) {
    me.value = (await api<{ user: Player }>('/api/auth/login', { method: 'POST', body: { email, password } })).user
    loaded.value = true
  }

  async function register(body: { email: string, username: string, password: string, password_again: string }) {
    me.value = (await api<{ user: Player }>('/api/auth/register', { method: 'POST', body })).user
    loaded.value = true
  }

  async function logout(everywhere = false) {
    await api(everywhere ? '/api/auth/logout-all' : '/api/auth/logout', { method: 'POST' }).catch(() => {})
    me.value = null
    await navigateTo('/login')
  }

  return { me, loaded, load, login, register, logout }
}

export function useSiteConfig() {
  const config = useState<SiteConfig | null>('site-config', () => null)
  async function load() {
    if (!config.value) config.value = await api<SiteConfig>('/api/config').catch(() => null)
    return config.value
  }
  return { config, load }
}
