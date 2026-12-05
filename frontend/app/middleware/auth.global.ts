const PUBLIC = new Set(['/login', '/forgot-password', '/reset-password'])

export default defineNuxtRouteMiddleware(async (to) => {
  const player = await useAuth().load()
  if (!player && !PUBLIC.has(to.path)) {
    return navigateTo({ path: '/login', query: to.fullPath !== '/' ? { next: to.fullPath } : {} })
  }
  if (player && to.path === '/login') return navigateTo('/')
})
