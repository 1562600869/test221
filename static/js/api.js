const api = {
    async request(url, options = {}) {
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
            },
            credentials: 'include',
        };
        
        const response = await fetch(url, { ...defaultOptions, ...options });
        const data = await response.json();
        return data;
    },
    
    async getBoards() {
        return this.request('/api/boards');
    },
    
    async getPosts(boardId = null, page = 1) {
        let url = '/api/posts?page=' + page;
        if (boardId) url += '&board_id=' + boardId;
        return this.request(url);
    },
    
    async getPost(id) {
        return this.request('/api/posts/' + id);
    },
    
    async createPost(data) {
        return this.request('/api/posts', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },
    
    async updatePost(id, data) {
        return this.request('/api/posts/' + id, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    },
    
    async toggleTop(id) {
        return this.request('/api/posts/' + id + '/top', {
            method: 'POST',
        });
    },
    
    async toggleEssence(id) {
        return this.request('/api/posts/' + id + '/essence', {
            method: 'POST',
        });
    },
    
    async getComments(postId) {
        return this.request('/api/comments/' + postId);
    },
    
    async createComment(data) {
        return this.request('/api/comments', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },
    
    async likeComment(commentId) {
        return this.request('/api/likes', {
            method: 'POST',
            body: JSON.stringify({ comment_id: commentId }),
        });
    },
    
    async register(username, password) {
        return this.request('/api/auth/register', {
            method: 'POST',
            body: JSON.stringify({ username, password }),
        });
    },
    
    async login(username, password) {
        return this.request('/api/auth/login', {
            method: 'POST',
            body: JSON.stringify({ username, password }),
        });
    },
    
    async logout() {
        return this.request('/api/auth/logout', {
            method: 'POST',
        });
    },
    
    async getUser() {
        return this.request('/api/user');
    },
    
    async search(query) {
        return this.request('/api/search?q=' + encodeURIComponent(query));
    },
    
    async report(data) {
        return this.request('/api/reports', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },
    
    async blockUser(blockedUserId) {
        return this.request('/api/blocks', {
            method: 'POST',
            body: JSON.stringify({ blocked_user_id: blockedUserId }),
        });
    },
    
    async getModerateList() {
        return this.request('/api/admin/moderate');
    },
    
    async approveItem(type, id) {
        return this.request('/api/admin/approve', {
            method: 'POST',
            body: JSON.stringify({ type, id }),
        });
    },
    
    async getReports() {
        return this.request('/api/admin/reports');
    },
};
