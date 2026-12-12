package com.tavernhub.app;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public class TavernStore {
    private final File stateFile;
    private JSONObject root;

    public TavernStore(Context context) throws Exception {
        this.stateFile = new File(context.getFilesDir(), "tavern_hub_state.json");
        loadOrSeed();
    }

    private synchronized void loadOrSeed() throws Exception {
        if (stateFile.exists() && stateFile.length() > 10) {
            byte[] buf = readFile(stateFile);
            root = new JSONObject(new String(buf, StandardCharsets.UTF_8));
            return;
        }
        root = new JSONObject();
        double now = System.currentTimeMillis() / 1000.0;

        JSONArray providers = new JSONArray();
        providers.put(mkProv("openai", "OpenAI", "openai", "https://api.openai.com/v1", "", "gpt-4o-mini", new String[]{"gpt-4o", "gpt-4o-mini", "gpt-4.1", "o3-mini"}, true));
        providers.put(mkProv("deepseek", "DeepSeek", "openai", "https://api.deepseek.com/v1", "", "deepseek-chat", new String[]{"deepseek-chat", "deepseek-reasoner"}, false));
        providers.put(mkProv("anthropic", "Anthropic Claude", "anthropic", "https://api.anthropic.com/v1", "", "claude-3-7-sonnet-20250219", new String[]{"claude-3-7-sonnet-20250219", "claude-3-5-sonnet-20241022"}, false));
        providers.put(mkProv("gemini", "Google Gemini", "gemini", "https://generativelanguage.googleapis.com/v1beta", "", "gemini-2.5-flash", new String[]{"gemini-2.5-pro", "gemini-2.5-flash"}, false));
        providers.put(mkProv("openrouter", "OpenRouter", "openai", "https://openrouter.ai/api/v1", "", "anthropic/claude-3.5-sonnet", new String[]{"anthropic/claude-3.5-sonnet", "openai/gpt-4o", "deepseek/deepseek-chat"}, false));
        providers.put(mkProv("siliconflow", "SiliconFlow (硅基流动)", "openai", "https://api.siliconflow.cn/v1", "", "Qwen/Qwen2.5-72B-Instruct", new String[]{"Qwen/Qwen2.5-72B-Instruct", "deepseek-ai/DeepSeek-V3"}, false));
        providers.put(mkProv("moonshot", "Moonshot (Kimi)", "openai", "https://api.moonshot.cn/v1", "", "moonshot-v1-32k", new String[]{"moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"}, false));
        providers.put(mkProv("qwen", "Qwen (通义千问)", "openai", "https://dashscope.aliyuncs.com/compatible-mode/v1", "", "qwen-plus", new String[]{"qwen-max", "qwen-plus", "qwen-turbo"}, false));
        providers.put(mkProv("zhipu", "Zhipu (智谱 GLM)", "openai", "https://open.bigmodel.cn/api/paas/v4", "", "glm-4-plus", new String[]{"glm-4-plus", "glm-4-flash"}, false));
        providers.put(mkProv("groq", "Groq", "openai", "https://api.groq.com/openai/v1", "", "llama-3.3-70b-versatile", new String[]{"llama-3.3-70b-versatile"}, false));
        providers.put(mkProv("ollama", "Ollama (本地)", "openai", "http://127.0.0.1:11434/v1", "ollama", "qwen2.5:7b", new String[]{"qwen2.5:7b", "llama3.1:8b"}, false));
        providers.put(mkProv("custom", "自定义代理 (OneAPI / NewAPI)", "openai", "https://your-proxy.example.com/v1", "", "gpt-4o", new String[]{"gpt-4o"}, false));
        root.put("providers", providers);

        JSONArray presets = new JSONArray();
        presets.put(mkPreset("preset-rp-balanced", "酒馆沉浸角色扮演（均衡）", true,
                "你正在进行沉浸式角色扮演。请严格保持角色设定、口吻与记忆连续性，结合环境描写与对话自然推进剧情。",
                "[系统提示] 优先参考被调用的记忆库节点与世界书设定，保持细节一致。", 0.85, 0.92, 40, 0.05, 1024));
        presets.put(mkPreset("preset-novel-creative", "长文小说创作（高创意）", false,
                "以细腻的文学笔触描写感官细节、光影氛围与人物心理。",
                "[写作指导] 每次回复注重场景连贯与伏笔呼应。", 1.05, 0.95, 60, 0.03, 2048));
        presets.put(mkPreset("preset-precise", "理性精准问答（低温度）", false,
                "清晰、严谨、结构化地回答用户问题，优先引用已有记忆库中的事实。",
                "", 0.30, 0.85, 20, 0.0, 1536));
        root.put("presets", presets);

        JSONArray chars = new JSONArray();
        JSONObject ch = new JSONObject();
        ch.put("id", "char-iris-tavern");
        ch.put("name", "艾莉丝 · 星港酒馆老板娘");
        ch.put("avatar", "anime:iris");
        ch.put("background", "");
        ch.put("tagline", "银雾星港「琥珀灯塔酒馆」主理人，掌握星域情报与古老记忆晶核");
        ch.put("description", "艾莉丝经营着位于轨道空间站第七区的琥珀灯塔酒馆，吧台下方藏着一台全息 3D 记忆星图，用来存放来往旅人的秘密与委托。");
        ch.put("personality", "从容、敏锐、带一点温柔的幽默感，对熟客非常护短。");
        ch.put("scenario", "夜色降临，银雾星港的霓虹透过落地窗洒在胡桃木吧台上，琥珀灯塔酒馆正放着舒缓的爵士乐。");
        ch.put("first_message", "*吧台后的暖金色吊灯轻轻晃动，艾莉丝擦拭着一只水晶杯，抬眼朝你微笑。*\n\n「欢迎回到琥珀灯塔，旅人。今晚想喝点什么，还是顺便调出 3D 记忆星图，查查我们上次留下的线索？」");
        ch.put("alternate_greetings", new JSONArray());
        ch.put("tags", new JSONArray().put("酒馆").put("默认角色"));
        ch.put("created_at", now);
        ch.put("updated_at", now);
        chars.put(ch);
        root.put("characters", chars);

        JSONArray personas = new JSONArray();
        personas.put(new JSONObject().put("id", "persona-traveler").put("name", "星港旅人")
                .put("avatar", "anime:traveler").put("tagline", "常驻琥珀灯塔酒馆的独立调查员")
                .put("description", "常驻琥珀灯塔酒馆的独立调查员。").put("is_active", true));
        root.put("personas", personas);

        JSONArray lores = new JSONArray();
        lores.put(new JSONObject().put("id", "lore-amber-tavern").put("name", "琥珀灯塔酒馆")
                .put("keywords", new JSONArray().put("琥珀灯塔").put("酒馆").put("吧台"))
                .put("content", "琥珀灯塔酒馆位于银雾星港第七区，是中立情报交换点，内置调用式 3D 记忆星图终端。")
                .put("enabled", true).put("priority", 100));
        root.put("lorebooks", lores);

        JSONArray sessions = new JSONArray();
        sessions.put(new JSONObject().put("id", "session-welcome").put("character_id", "char-iris-tavern").put("title", "琥珀灯塔初遇").put("created_at", now).put("updated_at", now));
        root.put("sessions", sessions);

        JSONArray messages = new JSONArray();
        messages.put(new JSONObject().put("id", "msg-welcome-1").put("session_id", "session-welcome").put("role", "assistant")
                .put("content", ch.getString("first_message")).put("recalled_memory_ids", new JSONArray()).put("meta", new JSONObject()).put("created_at", now));
        root.put("messages", messages);

        JSONObject mcfg = new JSONObject();
        mcfg.put("enabled", true).put("auto_recall", true).put("auto_extract", true).put("retrieval_mode", "hybrid")
                .put("top_k", 5).put("min_score", 0.12).put("max_inject_tokens", 1200).put("time_decay", 0.05)
                .put("embedding_enabled", false).put("embedding_base_url", "https://api.openai.com/v1").put("embedding_api_key", "").put("embedding_model", "text-embedding-3-small")
                .put("inject_template", "【调用式 3D 记忆库召回】\n{memories}")
                .put("layer_weights", new JSONObject().put("core", 1.35).put("relationship", 1.2).put("episodic", 1.05).put("lore", 1.0).put("working", 0.95))
                .put("visual_3d", new JSONObject().put("auto_rotate", true).put("show_edges", true).put("show_labels", true).put("pulse_on_recall", true).put("orbit_speed", 0.35));
        root.put("memory_config", mcfg);

        JSONObject vcfg = new JSONObject();
        vcfg.put("enabled", true).put("auto_play", false).put("strip_actions", true).put("provider", "browser")
                .put("base_url", "https://api.openai.com/v1").put("api_key", "").put("model", "tts-1").put("voice_id", "nova")
                .put("lang", "zh-CN").put("speed", 1.0).put("pitch", 1.0).put("volume", 0.9).put("response_format", "mp3")
                .put("gpt_sovits_url", "http://127.0.0.1:9880/tts").put("gpt_sovits_ref_audio", "").put("gpt_sovits_prompt_text", "")
                .put("character_voices", new JSONObject())
                .put("ambience", new JSONObject().put("enabled", false).put("preset", "rain").put("volume", 0.25));
        root.put("voice_config", vcfg);

        JSONArray mems = new JSONArray();
        mems.put(mkMem("mem-core-01", "琥珀灯塔酒馆中立誓约", "任何踏入琥珀灯塔酒馆的访客都受中立协议保护，情报交易以信任或记忆碎片结算。", "core", new String[]{"酒馆", "规则"}, 0.98, true, 0));
        mems.put(mkMem("mem-core-02", "艾莉丝的银蓝特调习惯", "旅人偏爱少冰的「星尘琥珀」，每次回来艾莉丝都会提前温杯。", "core", new String[]{"艾莉丝", "特调"}, 0.90, false, 1));
        mems.put(mkMem("mem-rel-01", "与旅人的初次合作", "三个月前旅人帮艾莉丝修好了吧台下方的 3D 记忆晶核投影仪。", "relationship", new String[]{"旅人", "3D记忆库"}, 0.92, false, 2));
        mems.put(mkMem("mem-rel-02", "暗号「雾散见灯」", "说出暗号「雾散见灯」时，艾莉丝会开启地下档案室并调出加密记忆层。", "relationship", new String[]{"暗号", "加密"}, 0.85, false, 3));
        mems.put(mkMem("mem-epi-01", "雨夜失落航图委托", "上周雨夜船长留下了半张破损的星域航图，另一半藏在旧灯塔遗迹。", "episodic", new String[]{"航图", "线索"}, 0.82, false, 4));
        mems.put(mkMem("mem-epi-02", "七号泊位异常信号", "昨晚七号泊位检测到短暂脉冲频率，与记忆晶核共振吻合。", "episodic", new String[]{"泊位", "晶核"}, 0.78, false, 5));
        mems.put(mkMem("mem-lore-01", "银雾星港三层架构", "银雾星港分为观测穹顶、商业港湾和旧引擎维护通道三层。", "lore", new String[]{"银雾星港", "世界观"}, 0.80, false, 6));
        mems.put(mkMem("mem-work-01", "待办：核对航图坐标", "今晚和艾莉丝一起比对破损航图与七号泊位信号的坐标交点。", "working", new String[]{"待办", "航图"}, 0.75, false, 7));
        root.put("memories", mems);

        save();
    }

    private JSONObject mkProv(String id, String name, String proto, String url, String key, String model, String[] models, boolean active) throws JSONException {
        JSONArray arr = new JSONArray();
        for (String m : models) arr.put(m);
        return new JSONObject().put("id", id).put("name", name).put("protocol", proto).put("base_url", url)
                .put("api_key", key).put("has_api_key", !key.isEmpty()).put("model", model)
                .put("available_models", arr).put("is_active", active);
    }

    private JSONObject mkPreset(String id, String name, boolean active, String sys, String post, double temp, double topP, int topK, double minP, int maxTok) throws JSONException {
        JSONObject p = new JSONObject().put("temperature", temp).put("top_p", topP).put("top_k", topK)
                .put("min_p", minP).put("frequency_penalty", 0.1).put("presence_penalty", 0.1)
                .put("repetition_penalty", 1.08).put("max_tokens", maxTok).put("context_length", 16384)
                .put("stop_sequences", new JSONArray()).put("stream", true);
        return new JSONObject().put("id", id).put("name", name).put("is_active", active)
                .put("system_prompt", sys).put("post_history_instructions", post).put("params", p);
    }

    private JSONObject mkMem(String id, String title, String content, String layer, String[] tags, double imp, boolean pinned, int idx) throws JSONException {
        JSONArray tArr = new JSONArray();
        for (String t : tags) tArr.put(t);
        double[] pos = assign3DPos(layer, idx, 8, id);
        double now = System.currentTimeMillis() / 1000.0;
        return new JSONObject().put("id", id).put("character_id", "char-iris-tavern").put("title", title)
                .put("content", content).put("layer", layer).put("tags", tArr).put("importance", imp)
                .put("pinned", pinned).put("recall_count", 0).put("last_recalled_at", 0)
                .put("pos", new JSONObject().put("x", pos[0]).put("y", pos[1]).put("z", pos[2]))
                .put("created_at", now).put("updated_at", now);
    }

    public static double layerRadius(String layer) {
        if ("core".equals(layer)) return 1.15;
        if ("relationship".equals(layer)) return 2.05;
        if ("lore".equals(layer)) return 3.85;
        if ("working".equals(layer)) return 4.65;
        return 2.95;
    }

    public static String layerColor(String layer) {
        if ("core".equals(layer)) return "#f5b942";
        if ("relationship".equals(layer)) return "#ff6b9d";
        if ("lore".equals(layer)) return "#a78bfa";
        if ("working".equals(layer)) return "#34d399";
        return "#38bdf8";
    }

    public static String layerLabel(String layer) {
        if ("core".equals(layer)) return "核心设定";
        if ("relationship".equals(layer)) return "关系羁绊";
        if ("lore".equals(layer)) return "世界知识";
        if ("working".equals(layer)) return "短期工作";
        return "情景记忆";
    }

    public static double[] assign3DPos(String layer, int index, int total, String seed) {
        double radius = layerRadius(layer);
        int h = Math.abs((layer + ":" + seed + ":" + index).hashCode());
        double golden = Math.PI * (3.0 - Math.sqrt(5.0));
        int n = Math.max(total, 6);
        double t = ((index + (h % 97) / 97.0) % n) / n;
        double yNorm = 1.0 - 2.0 * Math.min(Math.max(t, 0.05), 0.95);
        double ringR = Math.sqrt(Math.max(0.0, 1.0 - yNorm * yNorm));
        double theta = golden * (index + 1) + (h % 360) * Math.PI / 180.0;
        double r = radius * (0.92 + ((h >> 8) % 17) * 0.01);
        return new double[]{
                Math.round(Math.cos(theta) * ringR * r * 1000.0) / 1000.0,
                Math.round(yNorm * r * 0.72 * 1000.0) / 1000.0,
                Math.round(Math.sin(theta) * ringR * r * 1000.0) / 1000.0
        };
    }

    public synchronized void save() throws Exception {
        File tmp = new File(stateFile.getParentFile(), "tavern_hub_state.tmp");
        try (FileOutputStream fos = new FileOutputStream(tmp)) {
            fos.write(root.toString().getBytes(StandardCharsets.UTF_8));
        }
        tmp.renameTo(stateFile);
    }

    public synchronized JSONObject getBootstrap() throws JSONException {
        return new JSONObject()
                .put("providers", root.getJSONArray("providers"))
                .put("presets", root.getJSONArray("presets"))
                .put("characters", root.getJSONArray("characters"))
                .put("personas", root.getJSONArray("personas"))
                .put("lorebooks", root.getJSONArray("lorebooks"))
                .put("sessions", root.getJSONArray("sessions"))
                .put("memory_config", root.getJSONObject("memory_config"))
                .put("memory_graph", build3DGraph())
                .put("voice_config", root.getJSONObject("voice_config"));
    }

    public synchronized JSONArray getArray(String key) throws JSONException {
        return root.getJSONArray(key);
    }

    public synchronized JSONObject getObject(String key) throws JSONException {
        return root.getJSONObject(key);
    }

    public synchronized JSONObject updateConfig(String key, JSONObject patch) throws Exception {
        JSONObject cur = root.getJSONObject(key);
        mergeJson(cur, patch);
        save();
        return cur;
    }

    private void mergeJson(JSONObject target, JSONObject patch) throws JSONException {
        Iterator<String> it = patch.keys();
        while (it.hasNext()) {
            String k = it.next();
            Object v = patch.get(k);
            if (v instanceof JSONObject && target.optJSONObject(k) != null) {
                mergeJson(target.getJSONObject(k), (JSONObject) v);
            } else {
                target.put(k, v);
            }
        }
    }

    public synchronized JSONObject upsertById(String arrKey, JSONObject data, String prefix, boolean exclusiveActive) throws Exception {
        JSONArray arr = root.getJSONArray(arrKey);
        String id = data.optString("id", "").trim();
        if (id.isEmpty()) {
            id = prefix + "-" + UUID.randomUUID().toString().substring(0, 8);
            data.put("id", id);
        }
        if (exclusiveActive && data.optBoolean("is_active", false)) {
            for (int i = 0; i < arr.length(); i++) {
                arr.getJSONObject(i).put("is_active", false);
            }
        }
        if ("providers".equals(arrKey)) {
            data.put("has_api_key", !data.optString("api_key", "").isEmpty());
        }
        if ("memories".equals(arrKey)) {
            String layer = data.optString("layer", "episodic");
            if (!data.has("pos")) {
                double[] p = assign3DPos(layer, arr.length(), Math.max(arr.length(), 8), id);
                data.put("pos", new JSONObject().put("x", p[0]).put("y", p[1]).put("z", p[2]));
            }
            if (data.has("tags") && data.get("tags") instanceof String) {
                JSONArray ta = new JSONArray();
                for (String s : data.getString("tags").replace("，", ",").split(",")) {
                    if (!s.trim().isEmpty()) ta.put(s.trim());
                }
                data.put("tags", ta);
            }
        }
        if ("lorebooks".equals(arrKey) && data.has("keywords") && data.get("keywords") instanceof String) {
            JSONArray ka = new JSONArray();
            for (String s : data.getString("keywords").replace("，", ",").split(",")) {
                if (!s.trim().isEmpty()) ka.put(s.trim());
            }
            data.put("keywords", ka);
        }
        data.put("updated_at", System.currentTimeMillis() / 1000.0);

        int idx = findIndex(arr, id);
        if (idx >= 0) {
            JSONObject existing = arr.getJSONObject(idx);
            mergeJson(existing, data);
            save();
            return existing;
        } else {
            arr.put(data);
            save();
            return data;
        }
    }

    public synchronized boolean deleteById(String arrKey, String id) throws Exception {
        JSONArray arr = root.getJSONArray(arrKey);
        int idx = findIndex(arr, id);
        if (idx < 0) return false;
        JSONArray next = new JSONArray();
        for (int i = 0; i < arr.length(); i++) {
            if (i != idx) next.put(arr.get(i));
        }
        root.put(arrKey, next);
        save();
        return true;
    }

    public synchronized JSONObject findById(String arrKey, String id) throws JSONException {
        JSONArray arr = root.getJSONArray(arrKey);
        int idx = findIndex(arr, id);
        return idx >= 0 ? arr.getJSONObject(idx) : null;
    }

    public synchronized JSONObject getActive(String arrKey) throws JSONException {
        JSONArray arr = root.getJSONArray(arrKey);
        for (int i = 0; i < arr.length(); i++) {
            if (arr.getJSONObject(i).optBoolean("is_active", false)) return arr.getJSONObject(i);
        }
        return arr.length() > 0 ? arr.getJSONObject(0) : null;
    }

    private int findIndex(JSONArray arr, String id) throws JSONException {
        for (int i = 0; i < arr.length(); i++) {
            if (id.equals(arr.getJSONObject(i).optString("id"))) return i;
        }
        return -1;
    }

    public synchronized JSONArray listMessages(String sessionId) throws JSONException {
        JSONArray all = root.getJSONArray("messages");
        JSONArray out = new JSONArray();
        for (int i = 0; i < all.length(); i++) {
            JSONObject m = all.getJSONObject(i);
            if (sessionId.equals(m.optString("session_id"))) out.put(m);
        }
        return out;
    }

    public synchronized JSONObject addMessage(String sessionId, String role, String content, List<String> recalledIds) throws Exception {
        JSONObject m = new JSONObject();
        m.put("id", "msg-" + UUID.randomUUID().toString().substring(0, 8));
        m.put("session_id", sessionId);
        m.put("role", role);
        m.put("content", content);
        JSONArray rArr = new JSONArray();
        if (recalledIds != null) for (String rid : recalledIds) rArr.put(rid);
        m.put("recalled_memory_ids", rArr);
        m.put("meta", new JSONObject());
        m.put("created_at", System.currentTimeMillis() / 1000.0);
        root.getJSONArray("messages").put(m);
        save();
        return m;
    }

    public synchronized JSONObject build3DGraph() throws JSONException {
        JSONObject layers = new JSONObject();
        for (String l : new String[]{"core", "relationship", "episodic", "lore", "working"}) {
            layers.put(l, new JSONObject().put("label", layerLabel(l)).put("radius", layerRadius(l)).put("color", layerColor(l)));
        }
        JSONArray mems = root.getJSONArray("memories");
        JSONArray nodes = new JSONArray();
        List<Set<String>> tokenSets = new ArrayList<>();
        for (int i = 0; i < mems.length(); i++) {
            JSONObject m = mems.getJSONObject(i);
            String layer = m.optString("layer", "episodic");
            JSONObject n = new JSONObject(m.toString());
            n.put("layer_label", layerLabel(layer));
            n.put("color", layerColor(layer));
            nodes.put(n);
            tokenSets.add(tokenize(m.optString("title") + " " + m.optString("content")));
        }
        JSONArray edges = new JSONArray();
        for (int i = 0; i < mems.length(); i++) {
            for (int j = i + 1; j < mems.length(); j++) {
                Set<String> a = tokenSets.get(i), b = tokenSets.get(j);
                int inter = 0;
                for (String t : a) if (b.contains(t)) inter++;
                int uni = a.size() + b.size() - inter;
                double sim = uni > 0 ? (double) inter / uni : 0.0;
                if (sim >= 0.14) {
                    edges.put(new JSONObject()
                            .put("source", mems.getJSONObject(i).getString("id"))
                            .put("target", mems.getJSONObject(j).getString("id"))
                            .put("strength", Math.min(1.0, sim * 2.2)));
                }
            }
        }
        return new JSONObject().put("layers", layers).put("nodes", nodes).put("edges", edges);
    }

    public synchronized JSONObject recallMemories(String query, List<String> forcedIds) throws JSONException {
        JSONArray mems = root.getJSONArray("memories");
        JSONObject cfg = root.getJSONObject("memory_config");
        Set<String> forced = new HashSet<>(forcedIds != null ? forcedIds : Collections.<String>emptyList());
        Set<String> qToks = tokenize(query);
        String qLower = (query == null ? "" : query).toLowerCase(Locale.ROOT);
        int topK = Math.max(1, cfg.optInt("top_k", 5));
        double minScore = cfg.optDouble("min_score", 0.12);

        List<JSONObject> scored = new ArrayList<>();
        for (int i = 0; i < mems.length(); i++) {
            JSONObject m = mems.getJSONObject(i);
            String id = m.getString("id");
            boolean isForced = forced.contains(id);
            boolean isPinned = m.optBoolean("pinned", false);
            Set<String> dToks = tokenize(m.optString("title") + " " + m.optString("content"));
            int overlap = 0;
            for (String t : qToks) if (dToks.contains(t)) overlap++;
            double sim = qToks.isEmpty() ? 0.0 : (double) overlap / Math.sqrt(Math.max(1, qToks.size() * dToks.size()));
            JSONArray tags = m.optJSONArray("tags");
            if (tags != null) {
                for (int k = 0; k < tags.length(); k++) {
                    String tg = tags.optString(k, "").toLowerCase(Locale.ROOT);
                    if (!tg.isEmpty() && qLower.contains(tg)) sim += 0.35;
                }
            }
            double score = sim * (0.65 + 0.35 * m.optDouble("importance", 0.7));
            JSONArray reasons = new JSONArray();
            if (sim > 0.12) reasons.put("语义/关键词命中");
            if (isPinned) { score = Math.max(score, 0.9) + 0.1; reasons.put("常驻置顶"); }
            if (isForced) { score = 2.0; reasons.put("3D记忆库手动调用"); }
            if (isForced || isPinned || score >= minScore) {
                JSONObject item = new JSONObject(m.toString());
                item.put("score", Math.round(score * 1000.0) / 1000.0);
                item.put("forced", isForced);
                item.put("reasons", reasons.length() > 0 ? reasons : new JSONArray().put("权重召回"));
                scored.add(item);
            }
        }
        Collections.sort(scored, (a, b) -> Double.compare(b.optDouble("score"), a.optDouble("score")));
        JSONArray selected = new JSONArray();
        StringBuilder sb = new StringBuilder();
        int tokens = 0;
        for (JSONObject item : scored) {
            if (!item.optBoolean("forced") && selected.length() >= topK) continue;
            selected.put(item);
            String line = "- [" + layerLabel(item.optString("layer")) + "] " + item.optString("title") + "：" + item.optString("content");
            sb.append(line).append("\n");
            tokens += Math.max(10, line.length());
        }
        String tpl = cfg.optString("inject_template", "【调用式 3D 记忆库召回】\n{memories}");
        String formatted = sb.length() > 0 ? tpl.replace("{memories}", sb.toString().trim()) : "";
        return new JSONObject().put("query", query).put("items", selected).put("total_tokens", tokens).put("formatted", formatted);
    }

    private Set<String> tokenize(String text) {
        Set<String> set = new HashSet<>();
        if (text == null) return set;
        String lower = text.toLowerCase(Locale.ROOT);
        StringBuilder word = new StringBuilder();
        for (int i = 0; i < lower.length(); i++) {
            char c = lower.charAt(i);
            if (c >= 0x4e00 && c <= 0x9fff) {
                set.add(String.valueOf(c));
                if (i + 1 < lower.length() && lower.charAt(i + 1) >= 0x4e00 && lower.charAt(i + 1) <= 0x9fff) {
                    set.add(lower.substring(i, i + 2));
                }
            } else if (Character.isLetterOrDigit(c)) {
                word.append(c);
            } else if (word.length() > 0) {
                set.add(word.toString());
                word.setLength(0);
            }
        }
        if (word.length() > 0) set.add(word.toString());
        return set;
    }

    private static byte[] readFile(File f) throws Exception {
        try (FileInputStream fis = new FileInputStream(f); ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = fis.read(buf)) > 0) bos.write(buf, 0, n);
            return bos.toByteArray();
        }
    }
}
