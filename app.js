// 毛贝 (MaoBei) 微信小程序全局状态与私有数据飞轮存储
const KEYS = {
  PROFILE: 'maobei_pet_profile',
  RULES: 'maobei_pref_rules',
  DATASET: 'maobei_flywheel_dataset'
};

App({
  globalData: {
    pendingCamera: false,
    apiKey: '', // 请在本地填入你的智谱免费 API Key (open.bigmodel.cn)
    textModel: 'glm-4-flash',
    visionModel: 'glm-4.6v-flash',
    petProfile: { name: '豆包', breed: '金毛', age: '2岁' },
    memoryRules: [
      '优先做「拍宠短视频 + 母婴级玩具」双向引流',
      '10万-30万轻资产，优先复用毛绒和硅胶产线'
    ],
    dataset: []
  },

  onLaunch() {
    const p = wx.getStorageSync(KEYS.PROFILE);
    if (p && p.name) this.globalData.petProfile = p;
    const r = wx.getStorageSync(KEYS.RULES);
    if (Array.isArray(r)) this.globalData.memoryRules = r;
    const d = wx.getStorageSync(KEYS.DATASET);
    if (Array.isArray(d)) this.globalData.dataset = d;
  },

  savePetProfile(profile) {
    this.globalData.petProfile = profile;
    wx.setStorageSync(KEYS.PROFILE, profile);
  },

  saveMemoryRules(rules) {
    this.globalData.memoryRules = rules;
    wx.setStorageSync(KEYS.RULES, rules);
  },

  logFlywheel(eventType, payload) {
    const rec = {
      timestamp: new Date().toISOString(),
      task: eventType,
      pet: this.globalData.petProfile,
      payload
    };
    this.globalData.dataset.unshift(rec);
    if (this.globalData.dataset.length > 500) this.globalData.dataset.pop();
    wx.setStorageSync(KEYS.DATASET, this.globalData.dataset);
  }
});
