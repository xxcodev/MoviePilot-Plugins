import vue from '@vitejs/plugin-vue'
import federation from '@originjs/vite-plugin-federation'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [
    vue(),
    federation({
      name: 'AutoRemove',
      filename: 'remoteEntry.js',
      exposes: { './Page': './src/Page.vue', './Config': './src/Config.vue' },
      shared: { vue: { requiredVersion: false, generate: false, singleton: true } },
    }),
  ],
  build: {
    target: 'esnext',
    minify: false,
    outDir: '../plugins.v3/autoremove/dist',
    emptyOutDir: true,
    modulePreload: false,
    cssCodeSplit: true,
    rollupOptions: { input: 'src/host.ts' },
  },
  css: {
    postcss: {
      plugins: [
        {
          postcssPlugin: 'exclude-host-styles',
          Root(root) {
            root.walkRules((rule) => {
              if (/node_modules\/(vuetify|@mdi)\//.test(rule.source?.input.file || '')) rule.remove()
            })
          },
        },
      ],
    },
  },
})
