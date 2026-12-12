package com.tavernhub.app;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URL;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TavernLocalServer {
    private final Context context;
    private final TavernStore store;
    private final ExecutorService pool = Executors.newCachedThreadPool();
    private ServerSocket serverSocket;
    private volatile boolean running = false;

    public TavernLocalServer(Context context, TavernStore store) {
        this.context = context.getApplicationContext();
        this.store = store;
    }

    public void start() throws Exception {
        serverSocket = new ServerSocket(0, 32, InetAddress.getByName("127.0.0.1"));
        running = true;
        pool.execute(() -> {
            while (running) {
                try {
                    Socket sock = serverSocket.accept();
                    pool.execute(() -> handleClient(sock));
                } catch (Exception ignored) {
                }
            }
        });
    }

    public int getPort() { return serverSocket != null ? serverSocket.getLocalPort() : 0; }

    public void stop() {
        running = false;
        try { if (serverSocket != null) serverSocket.close(); } catch (Exception ignored) {}
        pool.shutdownNow();
    }

    private void handleClient(Socket sock) {
        try (Socket s = sock; InputStream in = s.getInputStream(); OutputStream out = s.getOutputStream()) {
            String reqLine = readLine(in);
            if (reqLine == null || reqLine.isEmpty()) return;
            String[] parts = reqLine.split(" ");
            if (parts.length < 2) return;
            String method = parts[0], rawTarget = parts[1];
            String path = rawTarget.contains("?") ? rawTarget.substring(0, rawTarget.indexOf("?")) : rawTarget;
            int contentLength = 0;
            String headerLine;
            while ((headerLine = readLine(in)) != null && !headerLine.isEmpty()) {
                int idx = headerLine.indexOf(':');
                if (idx > 0 && headerLine.substring(0, idx).trim().equalsIgnoreCase("Content-Length")) {
                    contentLength = Integer.parseInt(headerLine.substring(idx + 1).trim());
                }
            }
            byte[] bodyBytes = new byte[contentLength];
            int read = 0;
            while (read < contentLength) {
                int n = in.read(bodyBytes, read, contentLength - read);
                if (n <= 0) break;
                read += n;
            }
            String bodyStr = new String(bodyBytes, StandardCharsets.UTF_8);
            if (!path.startsWith("/api/")) { serveAsset(out, path); return; }
            routeApi(method, path, bodyStr, out);
        } catch (Exception ignored) {
        }
    }

    private void routeApi(String method, String path, String bodyStr, OutputStream out) throws Exception {
        try {
            JSONObject data = bodyStr.trim().isEmpty() ? new JSONObject() : new JSONObject(bodyStr);
            if ("GET".equals(method)) {
                if ("/api/health".equals(path)) { sendJson(out, 200, new JSONObject().put("ok", true).put("app", "Tavern-Hub-Android").put("version", "1.1.0")); return; }
                if ("/api/bootstrap".equals(path)) { sendJson(out, 200, store.getBootstrap()); return; }
                if ("/api/memories/graph".equals(path)) { sendJson(out, 200, store.build3DGraph()); return; }
                if ("/api/memories/export".equals(path)) { sendJson(out, 200, new JSONObject().put("version", "1.0").put("config", store.getObject("memory_config")).put("memories", store.getArray("memories"))); return; }
                if (path.startsWith("/api/sessions/") && path.endsWith("/messages")) {
                    String sid = URLDecoder.decode(path.substring("/api/sessions/".length(), path.length() - "/messages".length()), "UTF-8");
                    sendJson(out, 200, new JSONObject().put("messages", store.listMessages(sid)));
                    return;
                }
                if (path.startsWith("/api/characters/") && path.endsWith("/export")) {
                    String cid = URLDecoder.decode(path.substring("/api/characters/".length(), path.length() - "/export".length()), "UTF-8");
                    JSONObject ch = store.findById("characters", cid);
                    if (ch == null) { sendJson(out, 404, new JSONObject().put("error", "Not found")); return; }
                    sendJson(out, 200, new JSONObject().put("spec", "chara_card_v2").put("spec_version", "2.0").put("data", ch));
                    return;
                }
            }
            if ("POST".equals(method)) {
                if ("/api/providers".equals(path)) { sendJson(out, 200, new JSONObject().put("provider", store.upsertById("providers", data, "custom", true))); return; }
                if (path.startsWith("/api/providers/") && path.endsWith("/test")) { sendJson(out, 200, testProvider(data)); return; }
                if (path.startsWith("/api/providers/") && path.endsWith("/models")) {
                    JSONArray models = fetchModels(data);
                    String pid = path.substring("/api/providers/".length(), path.length() - "/models".length());
                    sendJson(out, 200, new JSONObject().put("models", models).put("provider", store.upsertById("providers", new JSONObject().put("id", pid).put("available_models", models), "custom", false)));
                    return;
                }
                if ("/api/presets".equals(path)) { sendJson(out, 200, new JSONObject().put("preset", store.upsertById("presets", data, "preset", true))); return; }
                if ("/api/characters".equals(path)) { sendJson(out, 200, new JSONObject().put("character", store.upsertById("characters", data, "char", false))); return; }
                if ("/api/characters/import".equals(path)) {
                    JSONObject inner = data.optJSONObject("data") != null ? data.getJSONObject("data") : data;
                    if (inner.has("first_mes") && !inner.has("first_message")) inner.put("first_message", inner.getString("first_mes"));
                    sendJson(out, 200, new JSONObject().put("character", store.upsertById("characters", inner, "char", false)));
                    return;
                }
                if ("/api/personas".equals(path)) { sendJson(out, 200, new JSONObject().put("persona", store.upsertById("personas", data, "persona", true))); return; }
                if ("/api/lorebooks".equals(path)) { sendJson(out, 200, new JSONObject().put("lorebook", store.upsertById("lorebooks", data, "lore", false))); return; }
                if ("/api/sessions".equals(path)) {
                    String cid = data.getString("character_id");
                    JSONObject ch = store.findById("characters", cid);
                    JSONObject sess = store.upsertById("sessions", new JSONObject().put("character_id", cid).put("title", data.optString("title", "与 " + (ch != null ? ch.optString("name") : "角色") + " 的对话")), "sess", false);
                    if (ch != null && !ch.optString("first_message", "").isEmpty()) store.addMessage(sess.getString("id"), "assistant", ch.getString("first_message"), null);
                    sendJson(out, 200, new JSONObject().put("session", sess).put("messages", store.listMessages(sess.getString("id"))));
                    return;
                }
                if ("/api/memories".equals(path)) { sendJson(out, 200, new JSONObject().put("memory", store.upsertById("memories", data, "mem", false)).put("graph", store.build3DGraph())); return; }
                if ("/api/memories/import".equals(path)) {
                    JSONArray items = data.optJSONArray("memories");
                    int count = 0;
                    if (items != null) for (int i = 0; i < items.length(); i++) { store.upsertById("memories", items.getJSONObject(i), "mem", false); count++; }
                    sendJson(out, 200, new JSONObject().put("imported_count", count).put("graph", store.build3DGraph()));
                    return;
                }
                if ("/api/memories/recall".equals(path)) { sendJson(out, 200, store.recallMemories(data.optString("query", ""), jsonArrToList(data.optJSONArray("forced_ids")))); return; }
                if ("/api/voice/synthesize".equals(path)) { handleVoiceSynthesize(data, out); return; }
                if ("/api/chat".equals(path)) { handleChatSSE(data, out); return; }
            }
            if ("PUT".equals(method)) {
                if ("/api/memory/config".equals(path)) { sendJson(out, 200, new JSONObject().put("config", store.updateConfig("memory_config", data))); return; }
                if ("/api/voice/config".equals(path)) { sendJson(out, 200, new JSONObject().put("config", store.updateConfig("voice_config", data))); return; }
                if (path.startsWith("/api/messages/")) {
                    JSONObject msg = store.findById("messages", URLDecoder.decode(path.substring("/api/messages/".length()), "UTF-8"));
                    if (msg != null) { msg.put("content", data.optString("content", "")); store.save(); sendJson(out, 200, new JSONObject().put("ok", true)); return; }
                }
            }
            if ("DELETE".equals(method)) {
                String[][] map = {{"/api/providers/", "providers"}, {"/api/presets/", "presets"}, {"/api/characters/", "characters"}, {"/api/lorebooks/", "lorebooks"}, {"/api/sessions/", "sessions"}, {"/api/messages/", "messages"}, {"/api/memories/", "memories"}};
                for (String[] pair : map) {
                    if (path.startsWith(pair[0])) { sendJson(out, 200, new JSONObject().put("ok", store.deleteById(pair[1], URLDecoder.decode(path.substring(pair[0].length()), "UTF-8")))); return; }
                }
            }
            sendJson(out, 404, new JSONObject().put("error", "Not found: " + path));
        } catch (Exception e) {
            sendJson(out, 500, new JSONObject().put("error", e.getMessage() != null ? e.getMessage() : e.toString()));
        }
    }

    private void handleVoiceSynthesize(JSONObject data, OutputStream out) throws Exception {
        JSONObject cfg = new JSONObject(store.getObject("voice_config").toString());
        if (data.optJSONObject("config_override") != null) {
            JSONObject ov = data.getJSONObject("config_override");
            for (java.util.Iterator<String> it = ov.keys(); it.hasNext(); ) { String k = it.next(); cfg.put(k, ov.get(k)); }
        }
        String text = data.optString("text", "").replaceAll("`[^`]+`", "").replaceAll("\\[[^\\]]{1,120}\\]", "");
        if (cfg.optBoolean("strip_actions", true)) text = text.replaceAll("\\*[^*\\n]{1,240}\\*", "");
        text = text.replace("*", "").trim();
        if (text.isEmpty()) { sendJson(out, 200, new JSONObject().put("mode", "empty").put("text", "")); return; }
        String provider = cfg.optString("provider", "browser");
        if ("browser".equals(provider)) {
            sendJson(out, 200, new JSONObject().put("mode", "browser").put("text", text).put("lang", cfg.optString("lang", "zh-CN")).put("speed", cfg.optDouble("speed", 1.0)).put("pitch", cfg.optDouble("pitch", 1.0)).put("volume", cfg.optDouble("volume", 0.9)));
            return;
        }
        String urlStr = "openai".equals(provider) ? cfg.optString("base_url", "https://api.openai.com/v1").replaceAll("/+$", "") + "/audio/speech" : cfg.optString("gpt_sovits_url", "http://127.0.0.1:9880/tts");
        HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
        conn.setRequestMethod("POST"); conn.setDoOutput(true); conn.setRequestProperty("Content-Type", "application/json");
        if (!cfg.optString("api_key", "").isEmpty()) conn.setRequestProperty("Authorization", "Bearer " + cfg.getString("api_key"));
        JSONObject payload = "openai".equals(provider)
                ? new JSONObject().put("model", cfg.optString("model", "tts-1")).put("input", text).put("voice", cfg.optString("voice_id", "nova")).put("speed", cfg.optDouble("speed", 1.0))
                : new JSONObject().put("text", text).put("text_lang", "zh").put("ref_audio_path", cfg.optString("gpt_sovits_ref_audio", "")).put("prompt_text", cfg.optString("gpt_sovits_prompt_text", ""));
        try (OutputStream os = conn.getOutputStream()) { os.write(payload.toString().getBytes(StandardCharsets.UTF_8)); }
        if (conn.getResponseCode() >= 400) throw new RuntimeException("TTS HTTP " + conn.getResponseCode());
        sendBytes(out, 200, conn.getContentType() != null ? conn.getContentType() : "audio/mpeg", readAll(conn.getInputStream()));
    }

    private void handleChatSSE(JSONObject data, OutputStream out) throws Exception {
        String sessionId = data.optString("session_id"), userText = data.optString("message", "").trim();
        boolean regen = data.optBoolean("regenerate", false);
        List<String> forcedIds = jsonArrToList(data.optJSONArray("forced_memory_ids"));
        JSONObject sess = store.findById("sessions", sessionId);
        if (sess == null) { sendJson(out, 404, new JSONObject().put("error", "Session not found")); return; }
        JSONObject ch = store.findById("characters", sess.getString("character_id")), prov = store.getActive("providers"), preset = store.getActive("presets");
        if (!regen && !userText.isEmpty()) store.addMessage(sessionId, "user", userText, null);
        JSONObject recall = store.recallMemories(userText, forcedIds);
        JSONArray recalledItems = recall.getJSONArray("items");
        List<String> recalledIds = new ArrayList<>();
        for (int i = 0; i < recalledItems.length(); i++) recalledIds.add(recalledItems.getJSONObject(i).getString("id"));
        out.write("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n".getBytes(StandardCharsets.UTF_8));
        sendSse(out, "recall", new JSONObject().put("items", recalledItems).put("total_tokens", recall.optInt("total_tokens")));
        String apiKey = prov != null ? prov.optString("api_key", "") : "", baseUrl = prov != null ? prov.optString("base_url", "") : "";
        boolean isLocal = baseUrl.contains("127.0.0.1") || baseUrl.contains("localhost");
        try {
            String textOut = (apiKey.isEmpty() && !isLocal)
                    ? "*（安卓独立 APK 本地离线演示模式：在左侧「模型」页填入任意 OpenAI/DeepSeek/Claude/Gemini API Key 即可接入真实大模型）*\n\n" + (ch != null ? ch.optString("name") : "艾莉丝") + "听完你说的「" + userText + "」，点亮全息 3D 记忆星图，微笑着回应：\n「已同步召回 " + recalledIds.size() + " 个 3D 记忆节点。点击右上角随时可以旋转 3D 星图并手动调用记忆，也可以在左侧「声音」页开启原生语音朗读！」"
                    : callRemoteLLM(prov, preset, ch, recall.optString("formatted", ""), store.listMessages(sessionId));
            sendSse(out, "delta", new JSONObject().put("text", textOut));
            JSONObject saved = store.addMessage(sessionId, "assistant", textOut, recalledIds);
            sendSse(out, "done", new JSONObject().put("message", saved).put("recalled_ids", new JSONArray(recalledIds)));
        } catch (Exception e) {
            sendSse(out, "error", new JSONObject().put("error", e.getMessage() != null ? e.getMessage() : e.toString()));
        }
    }

    private String callRemoteLLM(JSONObject prov, JSONObject preset, JSONObject ch, String memBlock, JSONArray history) throws Exception {
        String proto = prov.optString("protocol", "openai"), base = prov.optString("base_url", "").replaceAll("/+$", ""), apiKey = prov.optString("api_key", ""), model = prov.optString("model", "gpt-4o-mini");
        JSONObject params = preset != null ? preset.optJSONObject("params") : new JSONObject();
        String sys = (preset != null ? preset.optString("system_prompt", "") : "") + "\n\n【角色设定】\n名称：" + (ch != null ? ch.optString("name") : "AI") + "\n" + (ch != null ? ch.optString("description") : "") + (memBlock.isEmpty() ? "" : "\n\n" + memBlock);
        if ("gemini".equals(proto)) {
            HttpURLConnection c = (HttpURLConnection) new URL(base + "/models/" + model + ":generateContent?key=" + apiKey).openConnection();
            c.setRequestMethod("POST"); c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json");
            JSONArray contents = new JSONArray();
            for (int i = Math.max(0, history.length() - 12); i < history.length(); i++) { JSONObject m = history.getJSONObject(i); contents.put(new JSONObject().put("role", "assistant".equals(m.optString("role")) ? "model" : "user").put("parts", new JSONArray().put(new JSONObject().put("text", m.optString("content"))))); }
            try (OutputStream os = c.getOutputStream()) { os.write(new JSONObject().put("contents", contents).put("systemInstruction", new JSONObject().put("parts", new JSONArray().put(new JSONObject().put("text", sys)))).toString().getBytes(StandardCharsets.UTF_8)); }
            return new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8)).getJSONArray("candidates").getJSONObject(0).getJSONObject("content").getJSONArray("parts").getJSONObject(0).getString("text");
        }
        if ("anthropic".equals(proto)) {
            HttpURLConnection c = (HttpURLConnection) new URL(base + "/messages").openConnection();
            c.setRequestMethod("POST"); c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json"); c.setRequestProperty("anthropic-version", "2023-06-01"); c.setRequestProperty("x-api-key", apiKey);
            JSONArray msgs = new JSONArray();
            for (int i = Math.max(0, history.length() - 12); i < history.length(); i++) { JSONObject m = history.getJSONObject(i); msgs.put(new JSONObject().put("role", m.optString("role")).put("content", m.optString("content"))); }
            try (OutputStream os = c.getOutputStream()) { os.write(new JSONObject().put("model", model).put("system", sys).put("messages", msgs).put("max_tokens", params != null ? params.optInt("max_tokens", 1024) : 1024).toString().getBytes(StandardCharsets.UTF_8)); }
            return new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8)).getJSONArray("content").getJSONObject(0).getString("text");
        }
        HttpURLConnection c = (HttpURLConnection) new URL(base + "/chat/completions").openConnection();
        c.setRequestMethod("POST"); c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json");
        if (!apiKey.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + apiKey);
        JSONArray msgs = new JSONArray().put(new JSONObject().put("role", "system").put("content", sys));
        for (int i = Math.max(0, history.length() - 16); i < history.length(); i++) { JSONObject m = history.getJSONObject(i); msgs.put(new JSONObject().put("role", m.optString("role")).put("content", m.optString("content"))); }
        try (OutputStream os = c.getOutputStream()) { os.write(new JSONObject().put("model", model).put("messages", msgs).put("stream", false).put("temperature", params != null ? params.optDouble("temperature", 0.85) : 0.85).put("max_tokens", params != null ? params.optInt("max_tokens", 1024) : 1024).toString().getBytes(StandardCharsets.UTF_8)); }
        return new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8)).getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content");
    }

    private JSONArray fetchModels(JSONObject prov) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(prov.optString("base_url", "").replaceAll("/+$", "") + "/models").openConnection();
        if (!prov.optString("api_key", "").isEmpty()) c.setRequestProperty("Authorization", "Bearer " + prov.optString("api_key"));
        JSONArray out = new JSONArray(), arr = new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8)).optJSONArray("data");
        if (arr != null) for (int i = 0; i < arr.length(); i++) out.put(arr.getJSONObject(i).optString("id"));
        return out;
    }

    private JSONObject testProvider(JSONObject prov) {
        try { return new JSONObject().put("ok", true).put("models_count", fetchModels(prov).length()); }
        catch (Exception e) { try { return new JSONObject().put("ok", false).put("error", e.toString()); } catch (Exception ignored) { return new JSONObject(); } }
    }

    private void serveAsset(OutputStream out, String reqPath) throws Exception {
        String rel = ("/".equals(reqPath) || reqPath.isEmpty()) ? "index.html" : reqPath.substring(1);
        try (InputStream is = context.getAssets().open("www/" + rel)) {
            String mime = rel.endsWith(".html") ? "text/html; charset=utf-8" : rel.endsWith(".css") ? "text/css; charset=utf-8" : rel.endsWith(".js") ? "application/javascript; charset=utf-8" : "application/octet-stream";
            sendBytes(out, 200, mime, readAll(is));
        } catch (Exception e) { sendJson(out, 404, new JSONObject().put("error", "Asset not found: " + rel)); }
    }

    private void sendSse(OutputStream out, String event, JSONObject payload) throws Exception { out.write(("event: " + event + "\ndata: " + payload.toString() + "\n\n").getBytes(StandardCharsets.UTF_8)); out.flush(); }
    private void sendJson(OutputStream out, int code, JSONObject obj) throws Exception { sendBytes(out, code, "application/json; charset=utf-8", obj.toString().getBytes(StandardCharsets.UTF_8)); }
    private void sendBytes(OutputStream out, int code, String mime, byte[] data) throws Exception { out.write(("HTTP/1.1 " + code + " OK\r\nContent-Type: " + mime + "\r\nContent-Length: " + data.length + "\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.UTF_8)); out.write(data); out.flush(); }
    private static List<String> jsonArrToList(JSONArray arr) { List<String> l = new ArrayList<>(); if (arr != null) for (int i = 0; i < arr.length(); i++) l.add(arr.optString(i)); return l; }
    private static String readLine(InputStream in) throws Exception { ByteArrayOutputStream bos = new ByteArrayOutputStream(); int b; while ((b = in.read()) != -1) { if (b == '\n') break; if (b != '\r') bos.write(b); } return (b == -1 && bos.size() == 0) ? null : new String(bos.toByteArray(), StandardCharsets.UTF_8); }
    private static byte[] readAll(InputStream in) throws Exception { try (InputStream is = in; ByteArrayOutputStream bos = new ByteArrayOutputStream()) { byte[] buf = new byte[8192]; int n; while ((n = is.read(buf)) > 0) bos.write(buf, 0, n); return bos.toByteArray(); } }
}
