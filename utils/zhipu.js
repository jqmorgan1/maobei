// 智谱免费模型 wx.request 封装 (glm-4-flash / glm-4.6v-flash)
const ZHIPU_URL = 'https://open.bigmodel.cn/api/paas/v4/chat/completions';

function extractJson(text) {
  let cleaned = (text || '').replace(/<think>[\s\S]*?<\/think>/g, '').trim();
  const fence = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (fence) {
    cleaned = fence[1].trim();
  } else {
    const s = cleaned.indexOf('{');
    const e = cleaned.lastIndexOf('}');
    if (s !== -1 && e > s) cleaned = cleaned.slice(s, e + 1);
  }
  return JSON.parse(cleaned);
}

function callZhipu({ apiKey, model, messages, maxTokens = 2000 }) {
  return new Promise((resolve, reject) => {
    if (!apiKey) {
      reject(new Error('NO_API_KEY'));
      return;
    }
    wx.request({
      url: ZHIPU_URL,
      method: 'POST',
      timeout: 60000,
      header: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${apiKey}`
      },
      data: {
        model,
        messages,
        temperature: 0.7,
        max_tokens: maxTokens
      },
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300 && res.data && res.data.choices) {
          const content = res.data.choices[0].message.content;
          try {
            resolve(extractJson(content));
          } catch (e) {
            reject(new Error('AI 返回解析失败，请重试'));
          }
        } else {
          reject(new Error(`智谱请求失败 (${res.statusCode})`));
        }
      },
      fail(err) {
        reject(new Error(err.errMsg || '网络请求失败（请在微信开发者工具中开启不校验合法域名）'));
      }
    });
  });
}

function analyzePetSnap(apiKey, visionModel, base64DataUrl, isVideo) {
  const hint = isVideo
    ? '这是一段宠物短视频的关键封面帧，请结合动态感分析毛孩子的状态。'
    : '这是一张主人刚给宠物拍的照片。';

  const prompt = `你是『毛贝 MaoBei』极简宠物AI读心与选品顾问。${hint}
请严格返回纯JSON：
{
  "petMood": "2-4字情绪标签（如：精力过剩 / 撒娇求抱 / 有点无聊）",
  "energyScore": 86,
  "innerVoice": "一句幽默温暖、适合发朋友圈的宠物内心OS（25字内）",
  "behaviorInsight": "一句话极简分析宠物当前状态与陪伴需求",
  "recommendedToy": "推荐一款母婴级安全标准的益智/安抚玩具名称",
  "toyReason": "一句话说明为什么这款玩具适合它（自然引导Amazon/毛贝商城）",
  "amazonPrice": "$26.99"
}`;

  return callZhipu({
    apiKey,
    model: visionModel || 'glm-4.6v-flash',
    messages: [
      {
        role: 'user',
        content: [
          { type: 'image_url', image_url: { url: base64DataUrl } },
          { type: 'text', text: prompt }
        ]
      }
    ],
    maxTokens: 1000
  });
}

function runDailyRadarAI(apiKey, textModel, settings, memoryRules, prevItems) {
  const today = new Date().toISOString().slice(0, 10);
  const fbLines = (prevItems || [])
    .filter((i) => i.feedback !== 'none' || i.note)
    .map((i) => `- [${i.feedback === 'liked' ? '看好' : i.feedback === 'rejected' ? '排除' : '备注'}] ${i.title} ${i.note ? '：' + i.note : ''}`)
    .join('\n');

  const ruleLines = (memoryRules || []).map((r) => `- ${r}`).join('\n');

  const prompt = `今天是 ${today}。你是『毛贝』垂直宠物爆品预测专家。
资源背景：${settings.factoryProfile}；预算：${settings.budget}。
用户进化记忆规则：\n${ruleLines || '无'}
历史反馈：\n${fbLines || '无'}

请结合未来30-90天北美宠物趋势，输出3个差异化机会（覆盖 Amazon FBA / 拍宠App+Amazon / TikTok+Amazon），严格返回纯JSON：
{
  "pulse": "2句话总结今日北美宠物风向",
  "forecast": "2句话预测未来30-90天爆发点",
  "items": [
    {
      "id": "opp_new_1",
      "title": "产品/模式名",
      "channel": "Amazon FBA / App+Amazon / TikTok+Amazon",
      "price": "$25.99 - $32.99",
      "breakout": 89,
      "factoryFit": 92,
      "forecast": "一句话30-90天预测",
      "pros": ["优势1", "优势2"],
      "cons": ["风险/劣势1", "风险/劣势2"]
    }
  ]
}`;

  return callZhipu({
    apiKey,
    model: textModel || 'glm-4-flash',
    messages: [
      { role: 'system', content: '极简、犀利、只输出纯JSON的北美宠物爆品预测AI。' },
      { role: 'user', content: prompt }
    ],
    maxTokens: 2000
  });
}

module.exports = {
  analyzePetSnap,
  runDailyRadarAI
};
