package com.tavernhub.app;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URL;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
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

    public int getPort() {
        return serverSocket != null ? serverSocket.getLocalPort() : 0;
    }

    public void stop() {
        running = false;
        try {
            if (serverSocket != null) serverSocket.close();
        } catch (Exception ignored) {
        }
        pool.shutdownNow();
    }

    private void handleClient(Socket sock) {
        try (Socket s = sock; InputStream in = s.getInputStream(); OutputStream out = s.getOutputStream()) {
            String reqLine = readLine(in);
            if (reqLine == null || reqLine.isEmpty()) return;
            String[] parts = reqLine.split(" ");
            if (parts.length < 2) return;
            String method = parts[0];
            String rawTarget = parts[1];
            String path = rawTarget.contains("?") ? rawTarget.substring(0, rawTarget.indexOf("?")) : rawTarget;

            int contentLength = 0;
            String xFilename = "upload.png";
            String headerLine;
            while ((headerLine = readLine(in)) != null && !headerLine.isEmpty()) {
                int idx = headerLine.indexOf(':');
                if (idx > 0) {
                    String hk = headerLine.substring(0, idx).trim();
                    String hv = headerLine.substring(idx + 1).trim();
                    if (hk.equalsIgnoreCase("Content-Length")) contentLength = Integer.parseInt(hv);
                    else if (hk.equalsIgnoreCase("X-Filename")) xFilename = URLDecoder.decode(hv, "UTF-8");
                }
            }
            byte[] bodyBytes = new byte[contentLength];
            int read = 0;
            while (read < contentLength) {
                int n = in.read(bodyBytes, read, contentLength - read);
                if (n <= 0) break;
                read += n;
            }
            if ("POST".equals(method) && "/api/media/upload".equals(path)) {
                handleMediaUpload(bodyBytes, xFilename, out);
                return;
            }
            if ("GET".equals(method) && path.startsWith("/api/media/")) {
                handleMediaServe(path.substring("/api/media/".length()), out);
                return;
            }
            String bodyStr = new String(bodyBytes, StandardCharsets.UTF_8);

            if (!path.startsWith("/api/")) {
                serveAsset(out, path);
                return;
            }
            routeApi(method, path, bodyStr, out);
        } catch (Exception ignored) {
        }
    }

    private void routeApi(String method, String path, String bodyStr, OutputStream out) throws Exception {
        try {
            JSONObject data = bodyStr.trim().isEmpty() ? new JSONObject() : new JSONObject(bodyStr);

            if ("GET".equals(method)) {
                if ("/api/health".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("ok", true).put("app", "Tavern-Hub-Android").put("version", "1.1.2"));
                    return;
                }
                if ("/api/bootstrap".equals(path)) {
                    sendJson(out, 200, store.getBootstrap());
                    return;
                }
                if ("/api/memories/graph".equals(path)) {
                    sendJson(out, 200, store.build3DGraph());
                    return;
                }
                if ("/api/memories/export".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("version", "1.0").put("config", store.getObject("memory_config")).put("memories", store.getArray("memories")));
                    return;
                }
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
                if ("/api/providers".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("provider", store.upsertById("providers", data, "custom", true)));
                    return;
                }
                if (path.startsWith("/api/providers/") && path.endsWith("/test")) {
                    sendJson(out, 200, testProvider(data));
                    return;
                }
                if (path.startsWith("/api/providers/") && path.endsWith("/models")) {
                    JSONArray models = fetchModels(data);
                    String pid = path.substring("/api/providers/".length(), path.length() - "/models".length());
                    sendJson(out, 200, new JSONObject().put("models", models).put("provider", store.upsertById("providers", new JSONObject().put("id", pid).put("available_models", models), "custom", false)));
                    return;
                }
                if ("/api/presets".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("preset", store.upsertById("presets", data, "preset", true)));
                    return;
                }
                if ("/api/characters".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("character", store.upsertById("characters", data, "char", false)));
                    return;
                }
                if ("/api/characters/import".equals(path)) {
                    JSONObject inner = data.optJSONObject("data") != null ? data.getJSONObject("data") : data;
                    if (inner.has("first_mes") && !inner.has("first_message")) inner.put("first_message", inner.getString("first_mes"));
                    sendJson(out, 200, new JSONObject().put("character", store.upsertById("characters", inner, "char", false)));
                    return;
                }
                if ("/api/personas".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("persona", store.upsertById("personas", data, "persona", true)));
                    return;
                }
                if ("/api/lorebooks".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("lorebook", store.upsertById("lorebooks", data, "lore", false)));
                    return;
                }
                if ("/api/sessions".equals(path)) {
                    String cid = data.getString("character_id");
                    JSONObject ch = store.findById("characters", cid);
                    JSONObject sess = store.upsertById("sessions", new JSONObject().put("character_id", cid).put("title", data.optString("title", "与 " + (ch != null ? ch.optString("name") : "角色") + " 的对话")), "sess", false);
                    if (ch != null && !ch.optString("first_message", "").isEmpty()) {
                        store.addMessage(sess.getString("id"), "assistant", ch.getString("first_message"), null);
                    }
                    sendJson(out, 200, new JSONObject().put("session", sess).put("messages", store.listMessages(sess.getString("id"))));
                    return;
                }
                if ("/api/memories".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("memory", store.upsertById("memories", data, "mem", false)).put("graph", store.build3DGraph()));
                    return;
                }
                if ("/api/memories/import".equals(path)) {
                    JSONArray items = data.optJSONArray("memories");
                    int count = 0;
                    if (items != null) {
                        for (int i = 0; i < items.length(); i++) {
                            store.upsertById("memories", items.getJSONObject(i), "mem", false);
                            count++;
                        }
                    }
                    sendJson(out, 200, new JSONObject().put("imported_count", count).put("graph", store.build3DGraph()));
                    return;
                }
                if ("/api/memories/recall".equals(path)) {
                    sendJson(out, 200, store.recallMemories(data.optString("query", ""), jsonArrToList(data.optJSONArray("forced_ids"))));
                    return;
                }
                if ("/api/voice/synthesize".equals(path)) {
                    handleVoiceSynthesize(data, out);
                    return;
                }
                if ("/api/chat".equals(path)) {
                    handleChatSSE(data, out);
                    return;
                }
            }

            if ("PUT".equals(method)) {
                if ("/api/memory/config".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("config", store.updateConfig("memory_config", data)));
                    return;
                }
                if ("/api/voice/config".equals(path)) {
                    sendJson(out, 200, new JSONObject().put("config", store.updateConfig("voice_config", data)));
                    return;
                }
                if (path.startsWith("/api/messages/")) {
                    JSONObject msg = store.findById("messages", URLDecoder.decode(path.substring("/api/messages/".length()), "UTF-8"));
                    if (msg != null) {
                        msg.put("content", data.optString("content", ""));
                        store.save();
                        sendJson(out, 200, new JSONObject().put("ok", true));
                        return;
                    }
                }
            }

            if ("DELETE".equals(method)) {
                String[][] map = {
                        {"/api/providers/", "providers"}, {"/api/presets/", "presets"},
                        {"/api/characters/", "characters"}, {"/api/personas/", "personas"},
                        {"/api/lorebooks/", "lorebooks"}, {"/api/sessions/", "sessions"},
                        {"/api/messages/", "messages"}, {"/api/memories/", "memories"}
                };
                for (String[] pair : map) {
                    if (path.startsWith(pair[0])) {
                        sendJson(out, 200, new JSONObject().put("ok", store.deleteById(pair[1], URLDecoder.decode(path.substring(pair[0].length()), "UTF-8"))));
                        return;
                    }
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
            for (Iterator<String> it = ov.keys(); it.hasNext(); ) {
                String k = it.next();
                cfg.put(k, ov.get(k));
            }
        }
        String text = data.optString("text", "").replaceAll("`[^`]+`", "").replaceAll("\\[[^\\]]{1,120}\\]", "");
        if (cfg.optBoolean("strip_actions", true)) text = text.replaceAll("\\*[^*\\n]{1,240}\\*", "");
        text = text.replace("*", "").trim();
        if (text.isEmpty()) {
            sendJson(out, 200, new JSONObject().put("mode", "empty").put("text", ""));
            return;
        }
        String charId = data.optString("character_id", "");
        JSONObject charVoices = cfg.optJSONObject("character_voices");
        String voiceId = (charVoices != null && !charId.isEmpty() && !charVoices.optString(charId, "").isEmpty())
                ? charVoices.optString(charId)
                : cfg.optString("voice_id", "nova");

        String provider = cfg.optString("provider", "browser");
        if ("browser".equals(provider)) {
            sendJson(out, 200, new JSONObject()
                    .put("mode", "browser").put("text", text).put("voice_id", voiceId)
                    .put("lang", cfg.optString("lang", "zh-CN"))
                    .put("speed", cfg.optDouble("speed", 1.0))
                    .put("pitch", cfg.optDouble("pitch", 1.0))
                    .put("volume", cfg.optDouble("volume", 0.9)));
            return;
        }

        HttpURLConnection conn;
        JSONObject payload;
        if ("elevenlabs".equals(provider)) {
            String base = cfg.optString("base_url", "https://api.elevenlabs.io/v1").replaceAll("/+$", "");
            conn = (HttpURLConnection) new URL(base + "/text-to-speech/" + URLEncoder.encode(voiceId, "UTF-8")).openConnection();
            conn.setRequestProperty("xi-api-key", cfg.optString("api_key", ""));
            conn.setRequestProperty("Accept", "audio/mpeg");
            payload = new JSONObject().put("text", text).put("model_id", cfg.optString("model", "eleven_multilingual_v2"))
                    .put("voice_settings", new JSONObject().put("stability", cfg.optDouble("elevenlabs_stability", 0.5)).put("similarity_boost", cfg.optDouble("elevenlabs_similarity", 0.75)));
        } else if ("openai".equals(provider)) {
            String base = cfg.optString("base_url", "https://api.openai.com/v1").replaceAll("/+$", "");
            conn = (HttpURLConnection) new URL(base + "/audio/speech").openConnection();
            if (!cfg.optString("api_key", "").isEmpty()) conn.setRequestProperty("Authorization", "Bearer " + cfg.getString("api_key"));
            payload = new JSONObject().put("model", cfg.optString("model", "tts-1")).put("input", text).put("voice", voiceId).put("speed", cfg.optDouble("speed", 1.0));
        } else {
            conn = (HttpURLConnection) new URL(cfg.optString("gpt_sovits_url", "http://127.0.0.1:9880/tts")).openConnection();
            payload = new JSONObject().put("text", text).put("text_lang", "zh")
                    .put("ref_audio_path", cfg.optString("gpt_sovits_ref_audio", ""))
                    .put("prompt_text", cfg.optString("gpt_sovits_prompt_text", ""));
        }
        conn.setRequestMethod("POST");
        conn.setDoOutput(true);
        conn.setRequestProperty("Content-Type", "application/json");
        try (OutputStream os = conn.getOutputStream()) {
            os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
        }
        if (conn.getResponseCode() >= 400) throw new RuntimeException("TTS HTTP " + conn.getResponseCode());
        sendBytes(out, 200, conn.getContentType() != null ? conn.getContentType() : "audio/mpeg", readAll(conn.getInputStream()));
    }

    private String matchLorebooksText(JSONArray history) throws Exception {
        StringBuilder recent = new StringBuilder();
        for (int i = Math.max(0, history.length() - 4); i < history.length(); i++) {
            recent.append(history.getJSONObject(i).optString("content")).append("\n");
        }
        String lower = recent.toString().toLowerCase(Locale.ROOT);
        JSONArray lores = store.getArray("lorebooks");
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < lores.length(); i++) {
            JSONObject lb = lores.getJSONObject(i);
            if (!lb.optBoolean("enabled", true)) continue;
            JSONArray kws = lb.optJSONArray("keywords");
            if (kws == null) continue;
            for (int k = 0; k < kws.length(); k++) {
                String kw = kws.optString(k, "").toLowerCase(Locale.ROOT);
                if (!kw.isEmpty() && lower.contains(kw)) {
                    out.append("- ").append(lb.optString("name")).append("：").append(lb.optString("content")).append("\n");
                    break;
                }
            }
        }
        return out.length() > 0 ? "【世界书触发】\n" + out.toString().trim() : "";
    }

    private JSONObject maybeAutoExtractMemory(String charId, String userText) throws Exception {
        JSONObject mcfg = store.getObject("memory_config");
        if (!mcfg.optBoolean("enabled", true) || !mcfg.optBoolean("auto_extract", true)) return null;
        if (userText == null || userText.length() < 8) return null;
        String lower = userText.toLowerCase(Locale.ROOT);
        String[][] triggers = {{"记住", "core"}, {"我叫", "relationship"}, {"我喜欢", "relationship"}, {"约定", "episodic"}, {"暗号", "relationship"}, {"秘密", "episodic"}, {"remember", "core"}};
        for (String[] tr : triggers) {
            if (lower.contains(tr[0])) {
                String snippet = userText.length() > 120 ? userText.substring(0, 120) : userText;
                String title = "自动提取 · " + (snippet.length() > 14 ? snippet.substring(0, 14) : snippet);
                return store.upsertById("memories", new JSONObject()
                        .put("character_id", charId).put("title", title).put("content", snippet)
                        .put("layer", tr[1]).put("tags", "自动记忆," + tr[0]).put("importance", 0.86).put("pinned", false), "mem", false);
            }
        }
        return null;
    }

    private void handleChatSSE(JSONObject data, OutputStream out) throws Exception {
        String sessionId = data.optString("session_id");
        String userText = data.optString("message", "").trim();
        boolean regen = data.optBoolean("regenerate", false);
        List<String> forcedIds = jsonArrToList(data.optJSONArray("forced_memory_ids"));
        JSONObject sess = store.findById("sessions", sessionId);
        if (sess == null) { sendJson(out, 404, new JSONObject().put("error", "Session not found")); return; }
        JSONObject ch = store.findById("characters", sess.getString("character_id"));
        JSONObject prov = store.getActive("providers");
        JSONObject preset = store.getActive("presets");
        JSONObject persona = store.getActive("personas");
        if (!regen && !userText.isEmpty()) store.addMessage(sessionId, "user", userText, null);

        JSONArray history = store.listMessages(sessionId);
        JSONObject recall = store.recallMemories(userText, forcedIds);
        JSONArray recalledItems = recall.getJSONArray("items");
        List<String> recalledIds = new ArrayList<>();
        for (int i = 0; i < recalledItems.length(); i++) recalledIds.add(recalledItems.getJSONObject(i).getString("id"));

        out.write("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n".getBytes(StandardCharsets.UTF_8));
        sendSse(out, "recall", new JSONObject().put("items", recalledItems).put("total_tokens", recall.optInt("total_tokens")));

        String apiKey = prov != null ? prov.optString("api_key", "") : "";
        String baseUrl = prov != null ? prov.optString("base_url", "") : "";
        boolean isLocal = baseUrl.contains("127.0.0.1") || baseUrl.contains("localhost");
        StringBuilder fullReply = new StringBuilder();

        try {
            if (apiKey.isEmpty() && !isLocal) {
                String demo = "*（安卓独立 APK 离线演示模式：在左侧「模型」页填入任意 OpenAI/DeepSeek/Claude/Gemini/Ollama 密钥即刻切换真实大模型）*\n\n"
                        + (ch != null ? ch.optString("name") : "艾莉丝") + "听完你说的「" + userText + "」，点亮全息 3D 记忆星图，微笑着回应：\n"
                        + "「已同步召回 " + recalledIds.size() + " 个 3D 记忆节点。点击右上角随时可以双指缩放/拖拽旋转 3D 星图并手动调用记忆！」";
                fullReply.append(demo);
                sendSse(out, "delta", new JSONObject().put("text", demo));
            } else {
                String loreBlock = matchLorebooksText(history);
                streamRemoteLLM(prov, preset, ch, persona, loreBlock, recall.optString("formatted", ""), history, fullReply, out);
            }
            JSONObject saved = store.addMessage(sessionId, "assistant", fullReply.toString(), recalledIds);
            JSONObject autoMem = maybeAutoExtractMemory(ch != null ? ch.optString("id", "") : "", userText);
            JSONObject donePayload = new JSONObject().put("message", saved).put("recalled_ids", new JSONArray(recalledIds));
            if (autoMem != null) donePayload.put("auto_memory", autoMem);
            sendSse(out, "done", donePayload);
        } catch (Exception e) {
            sendSse(out, "error", new JSONObject().put("error", e.getMessage() != null ? e.getMessage() : e.toString()));
        }
    }

    private void streamRemoteLLM(JSONObject prov, JSONObject preset, JSONObject ch, JSONObject persona, String loreBlock, String memBlock, JSONArray history, StringBuilder fullReply, OutputStream out) throws Exception {
        String proto = prov.optString("protocol", "openai");
        String base = prov.optString("base_url", "").replaceAll("/+$", "");
        String apiKey = prov.optString("api_key", "");
        String model = prov.optString("model", "gpt-4o-mini");
        JSONObject params = preset != null ? preset.optJSONObject("params") : new JSONObject();

        StringBuilder sys = new StringBuilder();
        if (preset != null && !preset.optString("system_prompt", "").isEmpty()) sys.append(preset.getString("system_prompt")).append("\n\n");
        sys.append("【角色设定】\n名称：").append(ch != null ? ch.optString("name") : "AI").append("\n").append(ch != null ? ch.optString("description") : "");
        if (persona != null) sys.append("\n\n【用户人设】\n名称：").append(persona.optString("name")).append("\n").append(persona.optString("description"));
        if (!loreBlock.isEmpty()) sys.append("\n\n").append(loreBlock);
        if (!memBlock.isEmpty()) sys.append("\n\n").append(memBlock);

        if ("gemini".equals(proto)) {
            HttpURLConnection c = (HttpURLConnection) new URL(base + "/models/" + model + ":generateContent?key=" + apiKey).openConnection();
            c.setRequestMethod("POST"); c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json");
            JSONArray contents = new JSONArray();
            for (int i = Math.max(0, history.length() - 16); i < history.length(); i++) {
                JSONObject m = history.getJSONObject(i);
                contents.put(new JSONObject().put("role", "assistant".equals(m.optString("role")) ? "model" : "user").put("parts", new JSONArray().put(new JSONObject().put("text", m.optString("content")))));
            }
            JSONObject genCfg = new JSONObject().put("temperature", params != null ? params.optDouble("temperature", 0.85) : 0.85).put("topP", params != null ? params.optDouble("top_p", 0.92) : 0.92).put("maxOutputTokens", params != null ? params.optInt("max_tokens", 1024) : 1024);
            try (OutputStream os = c.getOutputStream()) { os.write(new JSONObject().put("contents", contents).put("generationConfig", genCfg).put("systemInstruction", new JSONObject().put("parts", new JSONArray().put(new JSONObject().put("text", sys.toString())))).toString().getBytes(StandardCharsets.UTF_8)); }
            String text = new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8)).getJSONArray("candidates").getJSONObject(0).getJSONObject("content").getJSONArray("parts").getJSONObject(0).getString("text");
            fullReply.append(text);
            sendSse(out, "delta", new JSONObject().put("text", text));
            return;
        }

        if ("anthropic".equals(proto)) {
            HttpURLConnection c = (HttpURLConnection) new URL(base + "/messages").openConnection();
            c.setRequestMethod("POST"); c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json"); c.setRequestProperty("anthropic-version", "2023-06-01"); c.setRequestProperty("x-api-key", apiKey);
            JSONArray msgs = new JSONArray();
            for (int i = Math.max(0, history.length() - 16); i < history.length(); i++) {
                JSONObject m = history.getJSONObject(i);
                msgs.put(new JSONObject().put("role", m.optString("role")).put("content", m.optString("content")));
            }
            try (OutputStream os = c.getOutputStream()) { os.write(new JSONObject().put("model", model).put("system", sys.toString()).put("messages", msgs).put("temperature", Math.min(1.0, params != null ? params.optDouble("temperature", 0.85) : 0.85)).put("max_tokens", params != null ? params.optInt("max_tokens", 1024) : 1024).toString().getBytes(StandardCharsets.UTF_8)); }
            String text = new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8)).getJSONArray("content").getJSONObject(0).getString("text");
            fullReply.append(text);
            sendSse(out, "delta", new JSONObject().put("text", text));
            return;
        }

        // OpenAI-compatible true SSE streaming
        boolean wantStream = params == null || params.optBoolean("stream", true);
        HttpURLConnection c = (HttpURLConnection) new URL(base + "/chat/completions").openConnection();
        c.setRequestMethod("POST"); c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json");
        if (!apiKey.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + apiKey);
        JSONArray msgs = new JSONArray().put(new JSONObject().put("role", "system").put("content", sys.toString()));
        for (int i = Math.max(0, history.length() - 20); i < history.length(); i++) {
            JSONObject m = history.getJSONObject(i);
            msgs.put(new JSONObject().put("role", m.optString("role")).put("content", m.optString("content")));
        }
        if (preset != null && !preset.optString("post_history_instructions", "").isEmpty()) {
            msgs.put(new JSONObject().put("role", "system").put("content", preset.getString("post_history_instructions")));
        }
        JSONObject reqBody = new JSONObject().put("model", model).put("messages", msgs).put("stream", wantStream)
                .put("temperature", params != null ? params.optDouble("temperature", 0.85) : 0.85)
                .put("top_p", params != null ? params.optDouble("top_p", 0.92) : 0.92)
                .put("max_tokens", params != null ? params.optInt("max_tokens", 1024) : 1024);
        try (OutputStream os = c.getOutputStream()) { os.write(reqBody.toString().getBytes(StandardCharsets.UTF_8)); }

        if (!wantStream) {
            JSONObject respObj = new JSONObject(new String(readAll(c.getInputStream()), StandardCharsets.UTF_8));
            JSONObject msgObj = respObj.getJSONArray("choices").getJSONObject(0).getJSONObject("message");
            String text = !msgObj.isNull("content") ? msgObj.optString("content", "") : "";
            fullReply.append(text);
            sendSse(out, "delta", new JSONObject().put("text", text));
            return;
        }

        try (BufferedReader br = new BufferedReader(new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
            String line;
            while ((line = br.readLine()) != null) {
                line = line.trim();
                if (!line.startsWith("data:")) continue;
                String payload = line.substring(5).trim();
                if ("[DONE]".equals(payload)) break;
                try {
                    JSONObject ev = new JSONObject(payload);
                    JSONArray choices = ev.optJSONArray("choices");
                    if (choices != null && choices.length() > 0) {
                        JSONObject delta = choices.getJSONObject(0).optJSONObject("delta");
                        String chunk = (delta != null && !delta.isNull("content")) ? delta.optString("content", "") : "";
                        if (!chunk.isEmpty()) {
                            fullReply.append(chunk);
                            sendSse(out, "delta", new JSONObject().put("text", chunk));
                        }
                    }
                } catch (Exception ignored) {
                }
            }
        }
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

    private void handleMediaUpload(byte[] bytes, String rawName, OutputStream out) throws Exception {
        if (bytes.length == 0 || bytes.length > 50 * 1024 * 1024) {
            sendJson(out, 400, new JSONObject().put("error", "媒体大小需在 1B ~ 50MB 之间"));
            return;
        }
        File dir = new File(context.getFilesDir(), "media");
        if (!dir.exists()) dir.mkdirs();
        String lower = rawName.toLowerCase(Locale.ROOT);
        String ext = ".png";
        for (String e : new String[]{".mp4", ".webm", ".mov", ".m4v", ".gif", ".webp", ".jpg", ".jpeg", ".png", ".svg"}) {
            if (lower.endsWith(e)) { ext = e; break; }
        }
        String fname = "media-" + UUID.randomUUID().toString().replace("-", "").substring(0, 12) + ext;
        try (FileOutputStream fos = new FileOutputStream(new File(dir, fname))) {
            fos.write(bytes);
        }
        boolean isVideo = ext.equals(".mp4") || ext.equals(".webm") || ext.equals(".mov") || ext.equals(".m4v");
        sendJson(out, 200, new JSONObject().put("url", "/api/media/" + fname).put("filename", fname).put("is_video", isVideo));
    }

    private void handleMediaServe(String fname, OutputStream out) throws Exception {
        if (!fname.matches("[a-zA-Z0-9._-]+")) { sendJson(out, 400, new JSONObject().put("error", "Invalid name")); return; }
        File f = new File(new File(context.getFilesDir(), "media"), fname);
        if (!f.isFile()) { sendJson(out, 404, new JSONObject().put("error", "Media not found")); return; }
        String lower = fname.toLowerCase(Locale.ROOT);
        String mime = lower.endsWith(".mp4") || lower.endsWith(".m4v") ? "video/mp4"
                : lower.endsWith(".webm") ? "video/webm"
                : lower.endsWith(".mov") ? "video/quicktime"
                : lower.endsWith(".gif") ? "image/gif"
                : lower.endsWith(".webp") ? "image/webp"
                : lower.endsWith(".jpg") || lower.endsWith(".jpeg") ? "image/jpeg"
                : lower.endsWith(".svg") ? "image/svg+xml"
                : "image/png";
        sendBytes(out, 200, mime, readAll(new FileInputStream(f)));
    }

    private void serveAsset(OutputStream out, String reqPath) throws Exception {
        String rel = ("/".equals(reqPath) || reqPath.isEmpty()) ? "index.html" : reqPath.substring(1);
        try (InputStream is = context.getAssets().open("www/" + rel)) {
            String mime = rel.endsWith(".html") ? "text/html; charset=utf-8"
                    : rel.endsWith(".css") ? "text/css; charset=utf-8"
                    : rel.endsWith(".js") ? "application/javascript; charset=utf-8"
                    : "application/octet-stream";
            sendBytes(out, 200, mime, readAll(is));
        } catch (Exception e) {
            sendJson(out, 404, new JSONObject().put("error", "Asset not found: " + rel));
        }
    }

    private void sendSse(OutputStream out, String event, JSONObject payload) throws Exception {
        out.write(("event: " + event + "\ndata: " + payload.toString() + "\n\n").getBytes(StandardCharsets.UTF_8));
        out.flush();
    }

    private void sendJson(OutputStream out, int code, JSONObject obj) throws Exception {
        sendBytes(out, code, "application/json; charset=utf-8", obj.toString().getBytes(StandardCharsets.UTF_8));
    }

    private void sendBytes(OutputStream out, int code, String mime, byte[] data) throws Exception {
        out.write(("HTTP/1.1 " + code + " OK\r\nContent-Type: " + mime + "\r\nContent-Length: " + data.length + "\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.UTF_8));
        out.write(data);
        out.flush();
    }

    private static List<String> jsonArrToList(JSONArray arr) {
        List<String> l = new ArrayList<>();
        if (arr != null) for (int i = 0; i < arr.length(); i++) l.add(arr.optString(i));
        return l;
    }

    private static String readLine(InputStream in) throws Exception {
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        int b;
        while ((b = in.read()) != -1) {
            if (b == '\n') break;
            if (b != '\r') bos.write(b);
        }
        return (b == -1 && bos.size() == 0) ? null : new String(bos.toByteArray(), StandardCharsets.UTF_8);
    }

    private static byte[] readAll(InputStream in) throws Exception {
        try (InputStream is = in; ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = is.read(buf)) > 0) bos.write(buf, 0, n);
            return bos.toByteArray();
        }
    }
}
