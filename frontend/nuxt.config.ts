export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  ssr: false,
  css: [
    '@fontsource/press-start-2p/latin-400.css',
    '@fontsource/vt323/400.css',
    '~/assets/css/main.css',
  ],
  devServer: { port: 3100, host: '127.0.0.1' },
  runtimeConfig: {
    gatewayUrl: 'http://127.0.0.1:8300',
    proxySecret: '',
  },
  app: {
    head: {
      htmlAttrs: { lang: 'en' },
      title: 'AI Arcade',
      meta: [
        { name: 'description', content: 'Three AI games behind one sign-in: Midnight Mansion, Fridge Wars and Quiz Showdown.' },
        { name: 'theme-color', content: '#0d0b1f' },
        { name: 'referrer', content: 'no-referrer' },
      ],
      link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
    },
    pageTransition: { name: 'page', mode: 'out-in' },
  },
  nitro: {
    routeRules: {
      '/api/**': { headers: { 'cache-control': 'no-store' } },
    },
  },
})
