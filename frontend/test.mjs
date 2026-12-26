// Smoke test the actual remoteEntry and CSS without NAS credentials or third-party requests.
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'

const html = `<!doctype html><meta charset="utf-8">
<style>body{margin:0;background:#f0eff7}#app{max-width:928px;margin:auto}button{border:none;background:none;padding:0}input{margin:0}</style>
<div id="app"></div>
<script type="module">
import * as Vue from '/vue.js'
import * as remote from '/plugins/AutoRemove/dist/assets/remoteEntry.js?v=1.3.0'
remote.init({vue:{[Vue.version]:{get:async()=>()=>Vue}}})
const config=location.search.includes('config'), live=location.search.includes('live')
const component=(await remote.get(config?'./Config':'./Page'))()
const status={enabled:true, dry_run:!live,options:[{value:'家庭影院',title:'家庭影院（Emby）'}], emby:['家庭影院'],
  percent:90,delay:1440,active:1,queue:[{key:'1',title:'星空',server:'家庭影院',percent:98,due:'明天'}],records:[]}
const data=(v)=>({success:true,message:'',data:v})
const shows=['山海之间','夏日来信','月光列车','岛屿漫游','城市的另一面','回到春天','旧时光','北方车站','指尖上的旅行','山海之间']
window.calls=[]
const api={
  get:async url=>data(url.endsWith('/status')?status:[{name:'小林',id:'u1'},{name:'阿青',id:'u2'}]),
  post:async (url,b)=>{
    window.calls.push([url,b])
    if(url.endsWith('/series'))return data({items:shows.map((name,i)=>({name,id:String(i+1),year:2026-i})).filter(s=>s.name.includes(b.query)),total:shows.length})
    if(url.endsWith('/sources'))return data({title:shows[b.series-1],sources:b.series==='1'?
      [{id:'1',formats:['STRM'],count:14,played:4,highest:'S02E04'},{id:'other',formats:['MKV'],count:10,played:1,highest:'S02E05'}]:
      [{id:'10',formats:['MP4'],count:15,played:14,highest:'S01E205'}]})
    if(url.endsWith('/locations'))return data({items:[
      {label:'资源库 STRM',path:'/library/资源库/strm/国漫/山海之间/Season 01'+(b.episode?'/S01E01.strm':'')},
      {label:'原始 STRM',path:'/library/下载/strm/QuarkStrm/山海之间'+(b.episode?'/01.strm':'')},
      {label:'网盘源视频',path:'/NetDisk/夸克网盘/MediaLibrary/山海之间'+(b.episode?'/01.mp4':'')}],warnings:[]})
    if(url.endsWith('/preview') && b.series==='10')return data({
      ticket:'local',mode:live?'delete':'preview',title:shows[9],unknown:0,ignored:0,
      sources:[{id:'10',formats:['MP4'],count:15}],
      rows:[{id:'205',source:'10',format:'MP4',season:1,code:'S01E205',name:'山海终章',reason:''}]})
    if(url.endsWith('/preview'))return data({ticket:'test',mode:live?'delete':'preview',title:shows[b.series-1],total:24,unknown:0,ignored:0,sources:[{id:b.series,formats:['STRM'],count:14},{id:'other',formats:['MKV'],count:10}],
      rows:['序章','入海','海岸线','新的旅程','终点'].map((name,i)=>({id:String(20+i),source:i===4?'other':b.series,format:i===4?'MKV':'STRM',season:i<4?1:2,code:'S0'+(i<4?1:2)+'E0'+(i+1),name,library:live?"/library/资源库/strm/国漫/山海之间/Season 01/S01E01.strm":"",targets:live&&i!==4&&i!==2?['/NetDisk/夸克网盘/MediaLibrary/剧集/'+i+'.mkv','/library/下载/strm/QuarkStrm/'+i+'.strm']:[],date:'2026-04-11',reason:i===2?'正在播放':''}))})
    if(url.endsWith('/execute'))return data({status:live?'已执行':'预演',reason:'模拟结果'})
    if(url.endsWith('/cancel')){status.queue=[];return data(null)}
    throw Error('Unexpected route')
  }
}
Vue.createApp(component,{pluginId:'AutoRemove',api,initialConfig:{enabled:true,servers:['家庭影院'],exclude_titles:'保留'},onSave:v=>{window.saved=v}}).mount('#app')
</script>`
const dir = new URL('../plugins.v3/autoremove/dist/assets/', import.meta.url)
const server = createServer(async (req, res) => {
  const path = req.url.split('?')[0]
  if (path === '/') {
    res.setHeader('Content-Type', 'text/html')
    return res.end(html)
  }
  try {
    res.setHeader('Content-Type', path.endsWith('.css') ? 'text/css' : 'text/javascript')
    if (path === '/vue.js')
      return res.end(
        await readFile(new URL('./node_modules/vue/dist/vue.esm-browser.prod.js', import.meta.url)),
      )
    if (!/^\/plugins\/AutoRemove\/dist\/assets\/[\w.-]+\.(js|css)$/.test(path)) throw Error()
    res.end(await readFile(new URL(path.split('/').pop(), dir)))
  } catch {
    res.writeHead(404)
    res.end()
  }
})
await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
const base = 'http://127.0.0.1:' + server.address().port
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true })
  const page = await browser.newPage({ viewport: { width: 940, height: 790 } })
  page.setDefaultTimeout(4500)
  const errors = []
  page.on('pageerror', (e) => {
    errors.push(e.message)
    console.error(e.message)
  })
  page.on('response', (r) => {
    if (r.status() >= 400) errors.push(r.url())
  })
  const btn = (name) => page.getByRole('button', { name, exact: true })
  const snap = async (name) => {
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    if (process.env.SNAP_DIR)
      await page.screenshot({ path: process.env.SNAP_DIR + '/' + name + '.png', fullPage: true })
  }
  for (const mode of ['preview', 'live']) {
    if (mode === 'live') await page.setViewportSize({ width: 360, height: 780 })
    await page.goto(base + '/?' + mode)
    await page.getByLabel('按此用户').selectOption('u2')
    await page.locator('.show').first().waitFor()
    assert.equal(
      await page.locator('.ar-ui').evaluate((el) => getComputedStyle(el).containerType),
      'inline-size',
    )
    await snap(mode + '-list')
    await page.getByPlaceholder('输入剧名').fill('山海')
    await page.locator('.show').getByText('山海之间').click()
    await page.getByText('已看至 S01E205').waitFor()
    assert.equal(await page.locator('.option').count(), 3)
    assert.equal(await page.evaluate(() => window.calls.some(([u]) => u.endsWith('/locations'))), false)
    assert(
      await page
        .locator('.option')
        .first()
        .evaluate((el) => el.offsetHeight < 155),
    )
    await snap(mode + '-picker')
    const first = page.locator('.option').first()
    await page.getByLabel(/ID other/).check()
    await first.getByText('查看目录').click()
    await page.getByText('/NetDisk/夸克网盘/MediaLibrary/山海之间').waitFor()
    assert(await page.getByLabel(/ID other/).isChecked())
    await snap(mode + '-folders')
    await first.getByText('收起目录').click()
    await btn('核对单集').click()
    await page.getByText('终点').waitFor()
    assert.equal(await page.getByText('序章').count(), 0)
    await page.getByText('切换来源', { exact: true }).click()
    await page.getByLabel(/MP4 · ID 10/).check()
    await btn('核对单集').click()
    await page.getByText('S01E205', { exact: true }).waitFor()
    assert.equal(await page.evaluate(() => window.calls.at(-1)[1].series), '10')
    assert.equal(await page.getByText('序章').count(), 0)
    await btn('切换来源').click()
    await first.getByRole('radio').check()
    await btn('核对单集').click()
    await page.getByText('正在播放').waitFor()
    await page.getByText(mode === 'live' ? /将同步删除源文件/ : /STRM 是播放指针/).waitFor()
    await page.getByLabel('筛选季').selectOption('1')
    await page.getByText('序章').click()
    const row = page.locator('.rowitem').first()
    assert.equal(await page.locator('.locations').count(), 0)
    await row.getByText('查看路径').click()
    await page.getByText(/S01E01.strm/).waitFor()
    assert(!(await row.getByRole('checkbox').isChecked()))
    assert.equal(
      await page.evaluate(() => window.calls.filter(([u]) => u.endsWith('/locations')).length),
      mode === 'live' ? 1 : 2,
    )
    await snap(mode + '-episode')
    await row.getByText('收起路径').click()
    await btn((mode === 'preview' ? '预演清理' : '立即删除') + ' 2 集').click()
    assert.equal(await page.evaluate(() => window.calls.some(([u]) => u.endsWith('/execute'))), false)
    await snap(mode + '-confirm')
    await btn((mode === 'preview' ? '确认预演' : '确认立即删除') + ' 2 集').click()
    await page.getByText(/处理完成/).waitFor()
    assert.deepEqual(await page.evaluate(() => window.calls.slice(-2).map(([, r]) => r.episode)), [
      '21',
      '23',
    ])
    assert.equal(
      await page.evaluate(() => window.calls.at(-1)[1].mode),
      mode === 'preview' ? 'preview' : 'delete',
    )
    await page.getByRole('button', { name: /待删除/ }).click()
    await btn('取消删除').click()
    await page.getByText('当前没有待删除的媒体').waitFor()
    await btn('历史记录').click()
    await page.getByText(/暂无记录/).waitFor()
    await page.goto(base + '/?config')
    await btn('保存设置').waitFor()
    await snap(mode + '-config')
    await page.getByText('来源目录映射').click()
    await page.getByLabel('硬链接映射').waitFor()
    assert(!(await page.getByLabel('同步删除源文件').isChecked()))
    await page.getByLabel('同步删除源文件').check()
    await btn('填入 /library 和夸克网盘示例').click()
    await page.getByLabel(/OpenList 直链前缀/).fill('http://openlist.invalid:5244/d/夸克网盘/MediaLibrary')
    await snap(mode + '-sources')
    await btn('保存设置').click()
    assert.equal(await page.evaluate(() => window.saved.sync_sources), true)
    assert.equal(await page.evaluate(() => window.saved.source_maps.split('\n').length), 3)
    assert.equal(await page.evaluate(() => window.saved.exclude_titles), '保留')
  }
  assert.deepEqual(errors, [])
  console.log(
    'Desktop & mobile: remote entry, CSS, selection, confirmation, results, queue, history and config OK',
  )
} finally {
  await browser?.close()
  server.close()
}
