// 后端 API 地址
// 优先使用 URL 参数 ?api=xxx，其次使用 FC 部署地址，最后回退 localhost
const API_BASE = (() => {
  const params = new URLSearchParams(window.location.search);
  if (params.get('api')) return params.get('api');
  if (window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1') {
    return 'https://resumeafunction-rnebowoxgl.cn-shanghai.fcapp.run';
  }
  return 'http://localhost:8080';
})();

const app = Vue.createApp({
  data() {
    return {
      // 状态
      currentStep: 1,
      loading: false,
      matching: false,
      error: '',
      isDragOver: false,

      // 文件
      uploadedFile: null,
      resumeId: '',

      // 解析结果
      resumeData: {
        basic_info: {},
        job_intent: null,
        background_info: null,
      },

      // JD
      jobDescription: '',

      // 匹配结果
      matchResult: {
        overall_score: 0,
        skill_match_rate: 0,
        experience_relevance: 0,
        skill_match_details: [],
        analysis: '',
      },

      // SVG 环形进度
      circumference: 2 * Math.PI * 54, // r=54
    };
  },

  methods: {
    // ===== 文件操作 =====
    triggerUpload() {
      this.$refs.fileInput.click();
    },

    handleFileSelect(e) {
      const file = e.target.files[0];
      if (file) this.setFile(file);
    },

    handleDrop(e) {
      this.isDragOver = false;
      const file = e.dataTransfer.files[0];
      if (file) this.setFile(file);
    },

    setFile(file) {
      if (!file.name.toLowerCase().endsWith('.pdf')) {
        this.error = '仅支持 PDF 格式文件';
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        this.error = '文件大小超过 10MB 限制';
        return;
      }
      this.uploadedFile = file;
      this.error = '';
    },

    clearFile() {
      this.uploadedFile = null;
      if (this.$refs.fileInput) this.$refs.fileInput.value = '';
    },

    formatSize(bytes) {
      if (bytes < 1024) return bytes + ' B';
      if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
      return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    },

    calcOffset(score) {
      const value = Math.max(0, Math.min(100, score));
      return this.circumference - (value / 100) * this.circumference;
    },

    // ===== API 调用 =====
    async uploadAndParse() {
      if (!this.uploadedFile) return;
      this.loading = true;
      this.error = '';

      const form = new FormData();
      form.append('file', this.uploadedFile);

      try {
        const res = await fetch(`${API_BASE}/api/resume/parse`, {
          method: 'POST',
          body: form,
        });

        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || '解析失败');
        }

        const data = await res.json();
        this.resumeId = data.resume_id;
        this.resumeData = data.parsed;
        this.currentStep = 2;
      } catch (e) {
        this.error = e.message || '网络错误，请检查后端服务是否运行';
      } finally {
        this.loading = false;
      }
    },

    async doMatch() {
      if (!this.jobDescription.trim() || !this.uploadedFile) return;
      this.matching = true;
      this.error = '';

      const form = new FormData();
      form.append('file', this.uploadedFile);
      form.append('job_description', this.jobDescription);

      try {
        const res = await fetch(`${API_BASE}/api/resume/match`, {
          method: 'POST',
          body: form,
        });

        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || '匹配失败');
        }

        const data = await res.json();
        this.matchResult = data.match;
        this.currentStep = 3;
      } catch (e) {
        this.error = e.message || '网络错误，请检查后端服务是否运行';
      } finally {
        this.matching = false;
      }
    },

    // ===== 导航 =====
    resetToStep1() {
      this.currentStep = 1;
      this.clearFile();
      this.resumeData = { basic_info: {}, job_intent: null, background_info: null };
      this.matchResult = { overall_score: 0, skill_match_rate: 0, experience_relevance: 0, skill_match_details: [], analysis: '' };
      this.jobDescription = '';
    },

    resetAll() {
      this.resetToStep1();
    },
  },
});

app.mount('#app');
