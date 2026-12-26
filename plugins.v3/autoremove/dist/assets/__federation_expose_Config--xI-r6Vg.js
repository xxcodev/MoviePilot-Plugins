import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { c as createLucideIcon, _ as _sfc_main$1, S as ShieldCheck, a as _export_sfc } from './_plugin-vue_export-helper-_eUv5Ujj.js';
import { c as client, e as errorMessage } from './index-Dsw5dnFc.js';

/**
 * @license lucide-vue-next v0.562.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */


const ListFilter = createLucideIcon("list-filter", [
  ["path", { d: "M2 5h20", key: "1fs1ex" }],
  ["path", { d: "M6 12h12", key: "8npq4p" }],
  ["path", { d: "M9 19h6", key: "456am0" }]
]);

/**
 * @license lucide-vue-next v0.562.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */


const MonitorPlay = createLucideIcon("monitor-play", [
  [
    "path",
    {
      d: "M15.033 9.44a.647.647 0 0 1 0 1.12l-4.065 2.352a.645.645 0 0 1-.968-.56V7.648a.645.645 0 0 1 .967-.56z",
      key: "vbtd3f"
    }
  ],
  ["path", { d: "M12 17v4", key: "1riwvh" }],
  ["path", { d: "M8 21h8", key: "1ev6f3" }],
  ["rect", { x: "2", y: "3", width: "20", height: "14", rx: "2", key: "x3v2xh" }]
]);

/**
 * @license lucide-vue-next v0.562.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */


const Save = createLucideIcon("save", [
  [
    "path",
    {
      d: "M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z",
      key: "1c8476"
    }
  ],
  ["path", { d: "M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7", key: "1ydtos" }],
  ["path", { d: "M7 3v4a1 1 0 0 0 1 1h7", key: "t51u73" }]
]);

/**
 * @license lucide-vue-next v0.562.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */


const Timer = createLucideIcon("timer", [
  ["line", { x1: "10", x2: "14", y1: "2", y2: "2", key: "14vaq8" }],
  ["line", { x1: "12", x2: "15", y1: "14", y2: "11", key: "17fdiu" }],
  ["circle", { cx: "12", cy: "14", r: "8", key: "1e1u0o" }]
]);

const {defineComponent:_defineComponent} = await importShared('vue');

const {toDisplayString:_toDisplayString,createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,vModelCheckbox:_vModelCheckbox,withDirectives:_withDirectives,unref:_unref,createVNode:_createVNode,normalizeClass:_normalizeClass,renderList:_renderList,Fragment:_Fragment,vModelText:_vModelText,vModelSelect:_vModelSelect,withModifiers:_withModifiers,withCtx:_withCtx,createBlock:_createBlock} = await importShared('vue');

const _hoisted_1 = {
  key: 0,
  class: "note danger"
};
const _hoisted_2 = { class: "line wrap switches" };
const _hoisted_3 = { class: "line" };
const _hoisted_4 = { class: "line" };
const _hoisted_5 = { class: "line" };
const _hoisted_6 = { class: "panel stack" };
const _hoisted_7 = { class: "line" };
const _hoisted_8 = { class: "line wrap" };
const _hoisted_9 = ["value"];
const _hoisted_10 = {
  key: 0,
  class: "sub"
};
const _hoisted_11 = { class: "panel stack" };
const _hoisted_12 = { class: "line" };
const _hoisted_13 = { class: "numbers" };
const _hoisted_14 = { class: "field" };
const _hoisted_15 = { class: "field" };
const _hoisted_16 = { class: "field" };
const _hoisted_17 = { class: "panel stack" };
const _hoisted_18 = { class: "line" };
const _hoisted_19 = { class: "line wrap" };
const _hoisted_20 = { class: "line" };
const _hoisted_21 = { class: "line" };
const _hoisted_22 = { key: 0 };
const _hoisted_23 = {
  key: 1,
  class: "field"
};
const _hoisted_24 = { class: "field" };
const _hoisted_25 = { class: "panel stack" };
const _hoisted_26 = { class: "line" };
const _hoisted_27 = { key: 0 };
const _hoisted_28 = ["open"];
const _hoisted_29 = { class: "stack" };
const _hoisted_30 = {
  key: 1,
  class: "danger"
};
const _hoisted_31 = { class: "field" };
const _hoisted_32 = ["required"];
const _hoisted_33 = { key: 2 };
const _hoisted_34 = { class: "field" };
const _hoisted_35 = ["required"];
const _hoisted_36 = { class: "field" };
const _hoisted_37 = ["required"];
const _hoisted_38 = { class: "sticky line wrap" };
const _hoisted_39 = ["disabled"];
const {onMounted,ref,computed} = await importShared('vue');
const _sfc_main = /* @__PURE__ */ _defineComponent({
  ...{ inheritAttrs: false },
  __name: "Config",
  props: {
    api: {},
    pluginId: {},
    initialConfig: {}
  },
  emits: ["save", "layout", "close", "switch"],
  setup(__props, { emit: __emit }) {
    const props = __props;
    const emit = __emit;
    const state = ref(), error = ref("");
    const c = ref({
      enabled: false,
      dry_run: true,
      servers: [],
      sync_sources: false,
      source_maps: "",
      openlist_prefix: "",
      openlist_mount: "",
      notify: false,
      watch_percent: 90,
      delay_minutes: 1440,
      poll_seconds: 30,
      media_types: ["movie", "episode"],
      scope: "all",
      include_titles: "",
      exclude_titles: "",
      ...JSON.parse(JSON.stringify(props.initialConfig || {}))
    });
    for (const k of ["servers", "media_types"]) {
      if (!Array.isArray(c.value[k]))
        c.value[k] = String(c.value[k] || "").split(/[,\n]/).map((s) => s.trim()).filter(Boolean);
    }
    for (const k of ["exclude_titles", "include_titles"]) {
      const v = c.value[k];
      if (Array.isArray(v)) c.value[k] = v.join("\n");
    }
    const options = computed(() => {
      const loaded = state.value?.options || [];
      return [
        ...loaded,
        ...c.value.servers.filter((s) => !loaded.some((o) => o.value === s)).map((value) => ({ value, title: value + "（不可用）" }))
      ];
    });
    function fillPaths() {
      c.value.source_maps = [
        "/library/资源库/file/电影|/library/下载/file/movie",
        "/library/资源库/file/电视剧|/library/下载/file/tv",
        "/library/资源库/strm|/library/下载/strm/QuarkStrm"
      ].join("\n");
      c.value.openlist_mount ||= "/NetDisk/夸克网盘/MediaLibrary";
    }
    const delay = computed(
      () => c.value.delay_minutes % 60 === 0 && c.value.delay_minutes > 0 ? c.value.delay_minutes / 60 + " 小时" : c.value.delay_minutes + " 分钟"
    );
    async function load() {
      try {
        state.value = await client(props)("status");
        error.value = "";
      } catch (e) {
        error.value = errorMessage(e);
      }
    }
    onMounted(() => {
      emit("layout", { maxWidth: "49rem" });
      load();
    });
    return (_ctx, _cache) => {
      return _openBlock(), _createBlock(_sfc_main$1, {
        title: "清理设置",
        onClose: _cache[18] || (_cache[18] = ($event) => emit("close"))
      }, {
        default: _withCtx(() => [
          _createElementVNode("form", {
            class: "stack",
            onSubmit: _cache[17] || (_cache[17] = _withModifiers(($event) => emit("save", { ...c.value }), ["prevent"]))
          }, [
            error.value ? (_openBlock(), _createElementBlock("div", _hoisted_1, [
              _createTextVNode(_toDisplayString(error.value) + " ", 1),
              _createElementVNode("button", {
                type: "button",
                onClick: load
              }, "重试")
            ])) : _createCommentVNode("", true),
            _createElementVNode("div", _hoisted_2, [
              _createElementVNode("label", _hoisted_3, [
                _withDirectives(_createElementVNode("input", {
                  type: "checkbox",
                  "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => c.value.enabled = $event)
                }, null, 512), [
                  [_vModelCheckbox, c.value.enabled]
                ]),
                _cache[19] || (_cache[19] = _createTextVNode("启用插件", -1))
              ]),
              _createElementVNode("label", _hoisted_4, [
                _withDirectives(_createElementVNode("input", {
                  type: "checkbox",
                  "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => c.value.dry_run = $event)
                }, null, 512), [
                  [_vModelCheckbox, c.value.dry_run]
                ]),
                _cache[20] || (_cache[20] = _createTextVNode("预演模式", -1))
              ]),
              _createElementVNode("label", _hoisted_5, [
                _withDirectives(_createElementVNode("input", {
                  type: "checkbox",
                  "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => c.value.notify = $event)
                }, null, 512), [
                  [_vModelCheckbox, c.value.notify]
                ]),
                _cache[21] || (_cache[21] = _createTextVNode("自动任务通知", -1))
              ])
            ]),
            _createElementVNode("p", {
              class: _normalizeClass(["line note", c.value.dry_run ? "safe" : "danger"])
            }, [
              _createVNode(_unref(ShieldCheck), { size: 18 }),
              _createTextVNode(" " + _toDisplayString(c.value.dry_run ? "自动和手动清理都只写记录，不会删除文件。" : "真实删除会影响所有用户，无法撤销。任意用户播放达标都可能触发自动清理。"), 1)
            ], 2),
            _createElementVNode("section", _hoisted_6, [
              _createElementVNode("h3", _hoisted_7, [
                _createVNode(_unref(MonitorPlay), { size: 18 }),
                _cache[22] || (_cache[22] = _createTextVNode("媒体服务器", -1))
              ]),
              _createElementVNode("div", _hoisted_8, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(options.value, (s) => {
                  return _openBlock(), _createElementBlock("label", {
                    key: s.value,
                    class: "line"
                  }, [
                    _withDirectives(_createElementVNode("input", {
                      type: "checkbox",
                      "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => c.value.servers = $event),
                      value: s.value
                    }, null, 8, _hoisted_9), [
                      [_vModelCheckbox, c.value.servers]
                    ]),
                    _createTextVNode(_toDisplayString(s.title), 1)
                  ]);
                }), 128)),
                !options.value.length ? (_openBlock(), _createElementBlock("span", _hoisted_10, _toDisplayString(state.value ? "未找到服务器，请先在 MoviePilot 中添加 Emby 或 Jellyfin。" : "正在加载…"), 1)) : _createCommentVNode("", true)
              ]),
              _cache[23] || (_cache[23] = _createElementVNode("small", null, "留空使用全部已启用的服务器。手动选剧仅支持 Emby。", -1))
            ]),
            _createElementVNode("section", _hoisted_11, [
              _createElementVNode("h3", _hoisted_12, [
                _createVNode(_unref(Timer), { size: 18 }),
                _cache[24] || (_cache[24] = _createTextVNode("自动清理时间", -1))
              ]),
              _createElementVNode("div", _hoisted_13, [
                _createElementVNode("label", _hoisted_14, [
                  _cache[25] || (_cache[25] = _createTextVNode("播放进度 (%)", -1)),
                  _withDirectives(_createElementVNode("input", {
                    "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => c.value.watch_percent = $event),
                    type: "number",
                    required: "",
                    min: "1",
                    max: "100"
                  }, null, 512), [
                    [
                      _vModelText,
                      c.value.watch_percent,
                      void 0,
                      { number: true }
                    ]
                  ])
                ]),
                _createElementVNode("label", _hoisted_15, [
                  _cache[26] || (_cache[26] = _createTextVNode("延迟 (分钟)", -1)),
                  _withDirectives(_createElementVNode("input", {
                    "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => c.value.delay_minutes = $event),
                    type: "number",
                    required: "",
                    min: "0",
                    max: "525600"
                  }, null, 512), [
                    [
                      _vModelText,
                      c.value.delay_minutes,
                      void 0,
                      { number: true }
                    ]
                  ])
                ]),
                _createElementVNode("label", _hoisted_16, [
                  _cache[27] || (_cache[27] = _createTextVNode("轮询 (秒)", -1)),
                  _withDirectives(_createElementVNode("input", {
                    "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => c.value.poll_seconds = $event),
                    type: "number",
                    required: "",
                    min: "10",
                    max: "600"
                  }, null, 512), [
                    [
                      _vModelText,
                      c.value.poll_seconds,
                      void 0,
                      { number: true }
                    ]
                  ])
                ])
              ]),
              _createElementVNode("small", null, "进度达到 " + _toDisplayString(c.value.watch_percent) + "% 并停止后等待 " + _toDisplayString(delay.value) + "，期间重播会取消任务。", 1)
            ]),
            _createElementVNode("section", _hoisted_17, [
              _createElementVNode("h3", _hoisted_18, [
                _createVNode(_unref(ListFilter), { size: 18 }),
                _cache[28] || (_cache[28] = _createTextVNode("自动监控范围", -1))
              ]),
              _createElementVNode("div", _hoisted_19, [
                _createElementVNode("label", _hoisted_20, [
                  _withDirectives(_createElementVNode("input", {
                    type: "checkbox",
                    value: "movie",
                    "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => c.value.media_types = $event)
                  }, null, 512), [
                    [_vModelCheckbox, c.value.media_types]
                  ]),
                  _cache[29] || (_cache[29] = _createTextVNode("电影", -1))
                ]),
                _createElementVNode("label", _hoisted_21, [
                  _withDirectives(_createElementVNode("input", {
                    type: "checkbox",
                    value: "episode",
                    "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => c.value.media_types = $event)
                  }, null, 512), [
                    [_vModelCheckbox, c.value.media_types]
                  ]),
                  _cache[30] || (_cache[30] = _createTextVNode("电视剧单集", -1))
                ]),
                _withDirectives(_createElementVNode("select", {
                  "onUpdate:modelValue": _cache[9] || (_cache[9] = ($event) => c.value.scope = $event),
                  "aria-label": "自动监控范围"
                }, [..._cache[31] || (_cache[31] = [
                  _createElementVNode("option", { value: "all" }, "全部标题", -1),
                  _createElementVNode("option", { value: "include" }, "只处理指定标题", -1)
                ])], 512), [
                  [_vModelSelect, c.value.scope]
                ])
              ]),
              !c.value.media_types.length ? (_openBlock(), _createElementBlock("small", _hoisted_22, "未选媒体类型，仅手动清理可用。")) : _createCommentVNode("", true),
              c.value.scope === "include" ? (_openBlock(), _createElementBlock("label", _hoisted_23, [
                _cache[32] || (_cache[32] = _createTextVNode("指定标题", -1)),
                _withDirectives(_createElementVNode("textarea", {
                  "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => c.value.include_titles = $event),
                  rows: "3",
                  placeholder: "每行一个完整剧名、片名或 ID"
                }, null, 512), [
                  [_vModelText, c.value.include_titles]
                ])
              ])) : _createCommentVNode("", true),
              _createElementVNode("label", _hoisted_24, [
                _cache[33] || (_cache[33] = _createTextVNode("永久保留（自动和手动均跳过）", -1)),
                _withDirectives(_createElementVNode("textarea", {
                  "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => c.value.exclude_titles = $event),
                  rows: "2",
                  placeholder: "每行一个标题、id:单集ID 或 series:剧目ID"
                }, null, 512), [
                  [_vModelText, c.value.exclude_titles]
                ])
              ]),
              _cache[34] || (_cache[34] = _createElementVNode("small", null, "同名剧建议使用 series:剧目ID。手动选剧独立于自动监控的类型和指定标题。", -1))
            ]),
            _createElementVNode("section", _hoisted_25, [
              _createElementVNode("h3", null, [
                _createElementVNode("label", _hoisted_26, [
                  _withDirectives(_createElementVNode("input", {
                    type: "checkbox",
                    "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => c.value.sync_sources = $event)
                  }, null, 512), [
                    [_vModelCheckbox, c.value.sync_sources]
                  ]),
                  _cache[35] || (_cache[35] = _createTextVNode("同步删除源文件", -1))
                ])
              ]),
              !c.value.sync_sources ? (_openBlock(), _createElementBlock("small", _hoisted_27, "仅请求媒体服务器删除条目。可单独配置映射，供「查看目录」只读核对源文件。")) : _createCommentVNode("", true),
              _createElementVNode("details", {
                open: c.value.sync_sources,
                class: "mapping"
              }, [
                _cache[41] || (_cache[41] = _createElementVNode("summary", null, "来源目录映射", -1)),
                _createElementVNode("div", _hoisted_29, [
                  c.value.sync_sources ? (_openBlock(), _createElementBlock("p", {
                    key: 0,
                    class: _normalizeClass(["note", c.value.dry_run ? "safe" : "danger"])
                  }, " 手动和自动清理均生效。真实删除会移除下载原件，影响做种。STRM 还会删除挂载网盘中的视频和原始指针。 ", 2)) : _createCommentVNode("", true),
                  c.value.servers.length !== 1 ? (_openBlock(), _createElementBlock("small", _hoisted_30, "请在上方只选一台服务器，才能核对来源映射。")) : _createCommentVNode("", true),
                  _createElementVNode("label", _hoisted_31, [
                    _cache[36] || (_cache[36] = _createTextVNode("硬链接映射 ", -1)),
                    _withDirectives(_createElementVNode("textarea", {
                      required: c.value.sync_sources,
                      "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => c.value.source_maps = $event),
                      rows: "4",
                      placeholder: "资源库目录|下载目录"
                    }, null, 8, _hoisted_32), [
                      [
                        _vModelText,
                        c.value.source_maps,
                        void 0,
                        { trim: true }
                      ]
                    ])
                  ]),
                  _cache[39] || (_cache[39] = _createElementVNode("small", null, "每行一组。容器路径不同时填「服务器资源库目录|MoviePilot 资源库目录|下载目录」。STRM 的下载目录填生成器输出根目录。匹配失败会跳过整项。", -1)),
                  !c.value.source_maps ? (_openBlock(), _createElementBlock("div", _hoisted_33, [
                    _createElementVNode("button", {
                      class: "action",
                      type: "button",
                      onClick: fillPaths
                    }, "填入 /library 和夸克网盘示例")
                  ])) : _createCommentVNode("", true),
                  _createElementVNode("label", _hoisted_34, [
                    _cache[37] || (_cache[37] = _createTextVNode("OpenList 直链前缀（仅 STRM） ", -1)),
                    _withDirectives(_createElementVNode("input", {
                      "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => c.value.openlist_prefix = $event),
                      type: "url",
                      required: !!c.value.openlist_mount,
                      placeholder: "http://主机:5244/d/夸克网盘/MediaLibrary"
                    }, null, 8, _hoisted_35), [
                      [
                        _vModelText,
                        c.value.openlist_prefix,
                        void 0,
                        { trim: true }
                      ]
                    ])
                  ]),
                  _createElementVNode("label", _hoisted_36, [
                    _cache[38] || (_cache[38] = _createTextVNode("MoviePilot 挂载目录（同步删除需可写） ", -1)),
                    _withDirectives(_createElementVNode("input", {
                      "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => c.value.openlist_mount = $event),
                      required: !!c.value.openlist_prefix,
                      placeholder: "/NetDisk/夸克网盘/MediaLibrary"
                    }, null, 8, _hoisted_37), [
                      [
                        _vModelText,
                        c.value.openlist_mount,
                        void 0,
                        { trim: true }
                      ]
                    ])
                  ]),
                  _cache[40] || (_cache[40] = _createElementVNode("small", null, "直链前缀不要包含签名或密钥。先预演并核对实际路径，确保视频没有被其他指针引用。", -1))
                ])
              ], 8, _hoisted_28)
            ]),
            _createElementVNode("div", _hoisted_38, [
              _cache[43] || (_cache[43] = _createElementVNode("p", { class: "sub grow" }, "更改启用状态、预演模式、同步或监控规则会清空待删除队列。", -1)),
              _createElementVNode("button", {
                class: "action",
                type: "button",
                onClick: _cache[16] || (_cache[16] = ($event) => emit("switch"))
              }, "查看数据"),
              _createElementVNode("button", {
                class: "action primary",
                type: "submit",
                disabled: !state.value || c.value.sync_sources && c.value.servers.length !== 1
              }, [
                _createVNode(_unref(Save), { size: 16 }),
                _cache[42] || (_cache[42] = _createTextVNode("保存设置 ", -1))
              ], 8, _hoisted_39)
            ])
          ], 32)
        ]),
        _: 1
      });
    };
  }
});

const Config = /* @__PURE__ */ _export_sfc(_sfc_main, [["__scopeId", "data-v-5a1d515d"]]);

export { Config as default };
