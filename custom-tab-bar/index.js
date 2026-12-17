Component({
  data: {
    selected: 0
  },
  methods: {
    goTab(e) {
      const i = Number(e.currentTarget.dataset.i);
      const urls = ['/pages/home/home', '/pages/me/me'];
      wx.switchTab({ url: urls[i] });
    },
    goCamera() {
      const pages = getCurrentPages();
      const cur = pages[pages.length - 1];
      if (cur && typeof cur.openCameraFromBar === 'function') {
        cur.openCameraFromBar();
      } else {
        wx.switchTab({
          url: '/pages/home/home',
          success() {
            const app = getApp();
            app.globalData.pendingCamera = true;
          }
        });
      }
    }
  }
});
