const app = getApp();

Page({
  data: {
    petProfile: {},
    memoryRules: [],
    newRule: '',
    datasetCount: 0
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 });
    }
    this.setData({
      petProfile: app.globalData.petProfile,
      memoryRules: app.globalData.memoryRules.slice(),
      datasetCount: (app.globalData.dataset || []).length
    });
  },

  onRuleInput(e) {
    this.setData({ newRule: e.detail.value });
  },

  onAddRule() {
    const v = (this.data.newRule || '').trim();
    if (!v) return;
    const rules = [v].concat(this.data.memoryRules);
    app.saveMemoryRules(rules);
    app.logFlywheel('preference_rule', { rule: v });
    this.setData({ memoryRules: rules, newRule: '', datasetCount: app.globalData.dataset.length });
    wx.showToast({ title: '已记住', icon: 'success' });
  },

  onDelRule(e) {
    const i = e.currentTarget.dataset.i;
    const rules = this.data.memoryRules.slice();
    rules.splice(i, 1);
    app.saveMemoryRules(rules);
    this.setData({ memoryRules: rules });
  },

  onCopyDataset() {
    const lines = (app.globalData.dataset || []).map((x) => JSON.stringify(x)).join('\n');
    if (!lines) {
      wx.showToast({ title: '先去拍宠或投票攒几条数据吧', icon: 'none' });
      return;
    }
    wx.setClipboardData({
      data: lines,
      success() {
        wx.showToast({ title: '已复制 JSONL 训练集', icon: 'success' });
      }
    });
  }
});
