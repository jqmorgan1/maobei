const zhipu = require('../../utils/zhipu');
const app = getApp();

Page({
  data: {
    petProfile: {},
    selectedDay: 0,
    feedMode: 'feed',
    activeSheet: '',
    detailTitle: '',
    detailBody: '',
    iceMatch: null,
    mediaPath: '',
    thumbPath: '',
    mediaType: 'image',
    isBusy: false,
    snapResult: null,
    days: [
      { key: '今', title: '今天 · 周四', score: 92, sub: '18°C · 宜出门', line: '18:00 草坪嗅闻 25 分钟，防今晚拆家', morning: '早间微凉，快走 15 分钟排泄即可。', afternoon: '出门前给一颗冻干舔食球安抚。', evening: '18:00 草坪自由嗅闻 25 分钟。' },
      { key: '明', title: '明天 · 周五', score: 68, sub: '11°C · 降温小雨', line: '出门前塞一颗冻干球，在家安抚 20 分钟', morning: '小雨湿滑缩短遛弯至 10 分钟。', afternoon: '气压偏低用冰镇硅胶球转移注意力。', evening: '室内玩 15 分钟藏零食寻宝。' },
      { key: '后', title: '后天 · 周六', score: 95, sub: '20°C · 晴朗极佳', line: '本周最佳日，带球去公园撒欢拍照', morning: '阳光柔和适合去草坪交朋友。', afternoon: '草坪抛接耐咬球并拍 5 秒视频。', evening: '回家多补温水并顺毛 5 分钟。' }
    ],
    posts: [
      { id: 0, photo: '/assets/pet_golden.jpg', name: '豆包', isVid: true, caption: '想玩藏食布书', detail: '精力过剩 · 建议先玩 15 分钟嗅闻藏食，很适合可机洗藏食嗅闻布书。' },
      { id: 1, photo: '/assets/pet_ragdoll.jpg', name: '年糕', isVid: false, caption: '求滚球陪玩', detail: '独处无聊 · 建议打开低噪自动滚动球陪玩 10 分钟，玩完给 3 颗冻干。' },
      { id: 2, photo: '/assets/pet_corgi.jpg', name: '汤圆', isVid: true, caption: '出门要冻干球', detail: '黏人求安抚 · 出门前 5 分钟给出冰镇硅胶舔食球缓解分离焦虑。' },
      { id: 3, photo: '/assets/pet_shorthair.jpg', name: '芝麻', isVid: false, caption: '吃太快换慢食盘', detail: '进食过快 · 建议把主粮铺在硅胶慢食舔盘里拉长到 8 分钟。' }
    ],
    events: [
      { id: 0, bg: 'linear-gradient(135deg,#FBE5D0,#EFA873)', title: '前滩滨江 · 周六草坪拍片局', time: '本周六 15:00', place: '前滩休闲公园草坪', gate: '信誉≥90 · 免疫验真', escrow: '¥29 到场秒退', joined: 16, limit: 20, matches: [{ name: '林溪', icebreaker: '豆包和奶茶都是2岁金毛，周六前滩草坪刚好让它俩闻闻交个朋友？' }] },
      { id: 1, bg: 'linear-gradient(135deg,#FCE7E2,#ECA596)', title: '徐汇滨江 · 周日宠物咖啡局', time: '本周日 14:00', place: '徐汇滨江江景露台', gate: '信誉≥92 · 免疫验真', escrow: '¥29 到场秒退', joined: 12, limit: 16, matches: [{ name: '安安', icebreaker: '年糕颜值太高啦！周日江景咖啡桌刚好一桌，顺便请教怎么拍猫不糊～' }] }
    ],
    coCreations: [
      { title: '防卡死冻干舔食球（对标 WOOF Pupsicle）', stage: '美亚 $20–$42 · 痛点改良', amazonPrice: '¥299', crowdPrice: '¥89', backed: 386, target: 500, pct: 77, adoptedCount: 3, votedColor: 0, colors: [{ name: '奶油杏', hex: '#E8A57B', pct: 62 }, { name: '鼠尾草绿', hex: '#7FA994', pct: 38 }], advice: '宽槽防冻卡扣告别拧不开 + 标配 DIY 硅胶冰格。', note: '' },
      { title: '无响哨耐咬藏食布书（对标 Outward Hound）', stage: '美亚 $15–$25 · 痛点改良', amazonPrice: '¥179', crowdPrice: '¥79', backed: 264, target: 300, pct: 88, adoptedCount: 2, votedColor: 0, colors: [{ name: '燕麦米', hex: '#DFD2BC', pct: 58 }, { name: '焦糖棕', hex: '#B97852', pct: 42 }], advice: '去掉易误吞小响哨改用母婴响纸 + 多层深口袋耐玩 15 分钟。', note: '' }
    ]
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 0 });
    }
    this.setData({ petProfile: app.globalData.petProfile });
    if (app.globalData.pendingCamera) {
      app.globalData.pendingCamera = false;
      this.openCameraFromBar();
    }
  },

  noop() {},

  onSelectDay(e) {
    this.setData({ selectedDay: Number(e.currentTarget.dataset.i) });
  },

  onSwitchFeed(e) {
    this.setData({ feedMode: e.currentTarget.dataset.m });
  },

  openCameraFromBar() {
    this.setData({ activeSheet: 'camera' });
  },

  openSheet(e) {
    const type = e.currentTarget.dataset.type;
    const idx = e.currentTarget.dataset.idx;
    if (type === 'postDetail') {
      const p = this.data.posts[idx];
      this.setData({ activeSheet: 'detail', detailTitle: `${p.name} · ${p.caption}`, detailBody: p.detail });
    } else if (type === 'eventDetail') {
      const ev = this.data.events[idx];
      this.setData({ activeSheet: 'detail', detailTitle: ev.title, detailBody: `${ev.gate} · ${ev.escrow}。到场扫码自动原路退押金，散场宠友互签信誉分。` });
    } else if (type === 'oppDetail') {
      const o = this.data.coCreations[idx];
      this.setData({ activeSheet: 'detail', detailTitle: `${o.title} (${o.crowdPrice})`, detailBody: `阶段：${o.stage}。前 ${o.target} 位享创始编号与内测半价，建议被采纳直接免单。` });
    } else {
      this.setData({ activeSheet: type });
    }
  },

  openIcebreaker(e) {
    const ev = this.data.events[e.currentTarget.dataset.ev];
    this.setData({ activeSheet: 'icebreaker', iceMatch: ev.matches[0] });
  },

  onSendGreeting() {
    wx.showToast({ title: '已发出招呼', icon: 'success' });
    this.closeSheet();
  },

  closeSheet() {
    this.setData({ activeSheet: '' });
  },

  onVoteColor(e) {
    const idx = e.currentTarget.dataset.idx;
    const ci = e.currentTarget.dataset.ci;
    const list = this.data.coCreations;
    if (list[idx].votedColor === ci) return;
    list[idx].votedColor = ci;
    list[idx].colors[ci].pct = Math.min(85, list[idx].colors[ci].pct + 2);
    list[idx].colors[1 - ci].pct = 100 - list[idx].colors[ci].pct;
    this.setData({ coCreations: list });
    app.logFlywheel('color_vote', { title: list[idx].title, color: list[idx].colors[ci].name });
    wx.showToast({ title: `已投 ${list[idx].colors[ci].name}`, icon: 'none' });
  },

  onNoteInput(e) {
    const idx = e.currentTarget.dataset.idx;
    const list = this.data.coCreations;
    list[idx].note = e.detail.value;
    this.setData({ coCreations: list });
  },

  onSubmitNote(e) {
    const idx = e.currentTarget.dataset.idx;
    const item = this.data.coCreations[idx];
    if (!item.note || !item.note.trim()) return;
    app.logFlywheel('product_feedback', { title: item.title, note: item.note.trim() });
    wx.showToast({ title: '已记下建议', icon: 'success' });
  },

  onChooseMedia() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image', 'video'],
      sourceType: ['album', 'camera'],
      maxDuration: 10,
      success: (res) => {
        const f = res.tempFiles[0];
        this.setData({
          mediaPath: f.tempFilePath,
          thumbPath: f.thumbTempFilePath || f.tempFilePath,
          mediaType: f.fileType,
          snapResult: null
        });
      }
    });
  },

  onRunSnap() {
    if (this.data.isBusy) return;
    if (!this.data.mediaPath) {
      this.setData({
        snapResult: {
          mood: '精力过剩',
          predict2h: '接下来 2 小时容易拆家',
          voice: '“快把零食藏进布书里，让我闻 15 分钟！”',
          advices: ['① 先玩 15 分钟嗅闻藏食', '② 抹一点无糖酸奶在舔盘上安抚', '③ 很适合「可机洗嗅闻布书」'],
          rated: ''
        }
      });
      return;
    }
    this.setData({ isBusy: true });
    const imgPath = this.data.mediaType === 'video' ? this.data.thumbPath : this.data.mediaPath;
    wx.getFileSystemManager().readFile({
      filePath: imgPath,
      encoding: 'base64',
      success: (r) => {
        zhipu
          .analyzePetSnap(app.globalData.apiKey, app.globalData.visionModel, `data:image/jpeg;base64,${r.data}`, this.data.mediaType === 'video')
          .then((res) => {
            this.setData({
              isBusy: false,
              snapResult: {
                mood: res.petMood || '活力满满',
                predict2h: res.behaviorInsight || '适合互动陪伴',
                voice: res.innerVoice || '快陪我玩会儿！',
                advices: [res.toyReason || '安排 15 分钟互动陪伴', `推荐：${res.recommendedToy || '母婴级嗅闻玩具'}`],
                rated: ''
              }
            });
          })
          .catch(() => {
            this.setData({ isBusy: false });
            wx.showToast({ title: '网络有点慢，再试一次', icon: 'none' });
          });
      }
    });
  },

  onRateSnap(e) {
    const ok = e.currentTarget.dataset.ok === '1';
    const sr = Object.assign({}, this.data.snapResult, { rated: ok ? 'yes' : 'no' });
    this.setData({ snapResult: sr });
    app.logFlywheel('snap_label', Object.assign({ accurate: ok, mediaType: this.data.mediaType }, sr));
    wx.showToast({ title: ok ? '已记下，越看越准' : '收到，下次更准', icon: 'none' });
  }
});
