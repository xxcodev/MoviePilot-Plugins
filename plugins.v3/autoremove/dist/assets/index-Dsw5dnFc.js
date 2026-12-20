function client(host) {
  return async function call(path, body, params) {
    const url = "plugin/" + (host.pluginId || "AutoRemove") + "/" + path;
    const options = { feedback: "silent", timeout: 55e3, params };
    const response = body ? await host.api.post(url, body, options) : await host.api.get(url, options);
    if (response?.success === false) throw new Error(response.message || "请求失败");
    if (response?.success === true) return response.data;
    return response;
  };
}
function errorMessage(e) {
  return e?.response?.data?.message || e?.message || "请求失败，请检查连接后重试";
}

export { client as c, errorMessage as e };
