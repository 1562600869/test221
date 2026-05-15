let currentUser = null;
let boards = [];
let currentBoardId = null;

const router = {
    routes: {},
    
    register(path, handler) {
        this.routes[path] = handler;
    },
    
    navigate(path, params = {}) {
        if (this.routes[path]) {
            this.routes[path](params);
        }
    },
};

async function init() {
    try {
        const user = await api.getUser();
        if (!user.error) {
            currentUser = user;
        }
    } catch (e) {}
    
    boards = await api.getBoards();
    
    router.register('/', renderHome);
    router.register('/board', renderBoard);
    router.register('/post', renderPost);
    router.register('/new-post', renderNewPost);
    router.register('/profile', renderProfile);
    router.register('/admin', renderAdmin);
    router.register('/search', renderSearch);
    
    updateNav();
    router.navigate('/');
}

function updateNav() {
    const nav = document.getElementById('nav');
    let html = '';
    
    if (currentUser) {
        html += `<span class="user-info">👤 ${currentUser.username}</span>`;
        html += `<span class="points-badge">⭐ ${currentUser.points} 分</span>`;
        html += `<button onclick="router.navigate('/profile')">个人中心</button>`;
        if (currentUser.is_admin) {
            html += `<button onclick="router.navigate('/admin')">管理后台</button>`;
        }
        html += `<button onclick="handleLogout()">退出</button>`;
    } else {
        html += `<button onclick="showLoginModal()">登录</button>`;
        html += `<button onclick="showRegisterModal()">注册</button>`;
    }
    
    nav.innerHTML = html;
}

async function renderHome() {
    const posts = await api.getPosts();
    const main = document.getElementById('main');
    
    main.innerHTML = `
        <div class="card">
            <h2>📁 版块列表</h2>
            <div class="boards-grid">
                ${boards.map(b => `
                    <div class="board-card" onclick="router.navigate('/board', {id: ${b.id}})">
                        <div class="board-icon">${b.icon || '📄'}</div>
                        <div class="board-name">${b.name}</div>
                        <div class="board-desc">${b.description || ''}</div>
                    </div>
                `).join('')}
            </div>
        </div>
        
        <div class="card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <h2>📝 最新帖子</h2>
                ${currentUser ? '<button class="btn btn-primary" onclick="router.navigate(\'/new-post\')">发帖</button>' : ''}
            </div>
            <div class="posts-list">
                ${posts.length ? posts.map(p => renderPostItem(p)).join('') : '<div class="empty-state"><div class="empty-state-icon">📭</div><p>暂无帖子</p></div>'}
            </div>
        </div>
    `;
}

function renderPostItem(post) {
    const tags = [];
    if (post.is_top) tags.push('<span class="tag tag-top">置顶</span>');
    if (post.is_essence) tags.push('<span class="tag tag-essence">精华</span>');
    tags.push(`<span class="tag tag-board">${post.board_name}</span>`);
    
    return `
        <div class="post-item" onclick="router.navigate('/post', {id: ${post.id}})">
            <div class="post-header">
                <div class="post-tags">${tags.join('')}</div>
            </div>
            <div class="post-title">${escapeHtml(post.title)}</div>
            <div class="post-meta">
                <span>👤 ${post.username}</span>
                <span>👁 ${post.view_count}</span>
                <span>💬 ${post.comment_count}</span>
                <span>🕐 ${formatTime(post.created_at)}</span>
            </div>
        </div>
    `;
}

async function renderBoard(params) {
    currentBoardId = params.id;
    const board = boards.find(b => b.id === params.id);
    const posts = await api.getPosts(params.id);
    const main = document.getElementById('main');
    
    main.innerHTML = `
        <div class="breadcrumb">
            <a onclick="router.navigate('/')">首页</a> / ${board.name}
        </div>
        <div class="card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <h2>${board.icon || '📄'} ${board.name}</h2>
                ${currentUser ? '<button class="btn btn-primary" onclick="router.navigate(\'/new-post\')">发帖</button>' : ''}
            </div>
            <p style="color: #666; margin-bottom: 20px;">${board.description || ''}</p>
            <div class="posts-list">
                ${posts.length ? posts.map(p => renderPostItem(p)).join('') : '<div class="empty-state"><div class="empty-state-icon">📭</div><p>暂无帖子</p></div>'}
            </div>
        </div>
    `;
}

async function renderPost(params) {
    const post = await api.getPost(params.id);
    const comments = await api.getComments(params.id);
    const main = document.getElementById('main');
    
    const isAuthor = currentUser && currentUser.id === post.user_id;
    const isAdmin = currentUser && currentUser.is_admin;
    
    main.innerHTML = `
        <div class="breadcrumb">
            <a onclick="router.navigate('/')">首页</a> / 
            <a onclick="router.navigate('/board', {id: ${post.board_id}})">${post.board_name}</a> / 
            ${post.title}
        </div>
        <div class="card post-detail">
            <h1 class="post-title">${escapeHtml(post.title)}</h1>
            <div class="post-author">
                <div class="author-avatar">${post.username[0].toUpperCase()}</div>
                <div>
                    <strong>${post.username}</strong>
                    <div style="color: #888; font-size: 13px;">
                        发布于 ${formatTime(post.created_at)} · ${post.view_count} 次浏览
                    </div>
                </div>
            </div>
            <div class="post-content">${parseMarkdown(post.content)}</div>
            
            <div class="post-actions">
                ${isAuthor ? `<button class="btn btn-secondary" onclick="editPost(${post.id})">✏️ 编辑</button>` : ''}
                ${isAdmin ? `<button class="btn btn-secondary" onclick="toggleTop(${post.id})">${post.is_top ? '取消置顶' : '置顶'}</button>` : ''}
                ${isAdmin ? `<button class="btn btn-secondary" onclick="toggleEssence(${post.id})">${post.is_essence ? '取消精华' : '加精华'}</button>` : ''}
                <button class="btn btn-secondary" onclick="reportPost(${post.id})">🚨 举报</button>
            </div>
            
            ${post.edit_history && post.edit_history.length ? `
                <div class="edit-history">
                    <h4>📜 编辑历史</h4>
                    ${post.edit_history.map(h => `
                        <div class="edit-item">
                            <div class="edit-item-header">
                                <span>${h.username} 编辑于 ${formatTime(h.created_at)}</span>
                            </div>
                        </div>
                    `).join('')}
                </div>
            ` : ''}
        </div>
        
        <div class="card">
            ${currentUser ? `
                <div class="comment-form">
                    <h3>💬 发表评论</h3>
                    <textarea id="comment-content" placeholder="写下你的评论..."></textarea>
                    <br><br>
                    <button class="btn btn-primary" onclick="submitComment(${post.id})">发表</button>
                </div>
            ` : '<p style="text-align: center; color: #888;">请先登录后发表评论</p>'}
        </div>
        
        <div class="card comments-section">
            <h3>💬 评论 (${countComments(comments)})</h3>
            ${renderComments(comments, post.id)}
        </div>
    `;
}

function countComments(comments) {
    let count = 0;
    function walk(arr) {
        arr.forEach(c => {
            count++;
            if (c.replies) walk(c.replies);
        });
    }
    walk(comments);
    return count;
}

function renderComments(comments, postId, parentId = 0, level = 0) {
    if (!comments || !comments.length) return '<p style="color: #888;">暂无评论</p>';
    
    return comments.map(c => `
        <div class="comment comment-level-${level}">
            <div class="comment-header">
                <span class="comment-author">${c.username}</span>
                <span class="comment-time">${formatTime(c.created_at)}</span>
            </div>
            <div class="comment-content">${escapeHtml(c.content)}</div>
            <div class="comment-actions">
                <button class="like-btn" onclick="likeComment(${c.id})">❤️ ${c.like_count}</button>
                ${level < 2 ? `<button onclick="replyToComment(${c.id}, ${c.level + 1}, ${postId})">↩️ 回复</button>` : ''}
                <button onclick="reportComment(${c.id})">🚨 举报</button>
            </div>
            ${c.replies && c.replies.length ? renderComments(c.replies, postId, c.id, level + 1) : ''}
        </div>
    `).join('');
}

function renderNewPost() {
    if (!currentUser) {
        alert('请先登录');
        router.navigate('/');
        return;
    }
    
    const main = document.getElementById('main');
    main.innerHTML = `
        <div class="breadcrumb">
            <a onclick="router.navigate('/')">首页</a> / 发布帖子
        </div>
        <div class="card">
            <h2>📝 发布帖子</h2>
            <div class="form-group">
                <label>选择版块</label>
                <select id="post-board">
                    ${boards.map(b => `<option value="${b.id}" ${b.id === currentBoardId ? 'selected' : ''}>${b.name}</option>`).join('')}
                </select>
            </div>
            <div class="form-group">
                <label>标题</label>
                <input type="text" id="post-title" placeholder="请输入标题">
            </div>
            <div class="form-group">
                <label>内容 (支持Markdown)</label>
                <textarea id="post-content" placeholder="请输入内容" rows="15"></textarea>
            </div>
            <p style="color: #888; font-size: 13px; margin-bottom: 20px;">
                💡 发帖后需要审核通过才能显示
            </p>
            <button class="btn btn-primary" onclick="submitPost()">发布</button>
        </div>
    `;
}

async function submitPost() {
    const boardId = document.getElementById('post-board').value;
    const title = document.getElementById('post-title').value.trim();
    const content = document.getElementById('post-content').value.trim();
    
    if (!title || !content) {
        alert('请填写标题和内容');
        return;
    }
    
    const result = await api.createPost({ board_id: boardId, title, content });
    if (result.error) {
        alert(result.error);
        return;
    }
    
    if (result.needs_moderation) {
        alert('帖子已提交，审核通过后显示');
    } else {
        alert('发帖成功，+5积分！');
    }
    currentUser.points += result.needs_moderation ? 0 : 5;
    updateNav();
    router.navigate('/');
}

let editingPostId = null;

async function editPost(postId) {
    const post = await api.getPost(postId);
    editingPostId = postId;
    
    const main = document.getElementById('main');
    main.innerHTML = `
        <div class="breadcrumb">
            <a onclick="router.navigate('/post', {id: ${postId}})">返回帖子</a> / 编辑帖子
        </div>
        <div class="card">
            <h2>✏️ 编辑帖子</h2>
            <p style="color: #888; margin-bottom: 20px;">⚠️ 仅发布后24小时内可编辑</p>
            <div class="form-group">
                <label>标题</label>
                <input type="text" id="edit-title" value="${escapeHtml(post.title)}">
            </div>
            <div class="form-group">
                <label>内容</label>
                <textarea id="edit-content" rows="15">${escapeHtml(post.content)}</textarea>
            </div>
            <button class="btn btn-primary" onclick="submitEdit()">保存</button>
            <button class="btn btn-secondary" onclick="router.navigate('/post', {id: ${postId}})">取消</button>
        </div>
    `;
}

async function submitEdit() {
    const title = document.getElementById('edit-title').value.trim();
    const content = document.getElementById('edit-content').value.trim();
    
    const result = await api.updatePost(editingPostId, { title, content });
    if (result.error) {
        alert(result.error);
        return;
    }
    
    alert('编辑成功');
    router.navigate('/post', { id: editingPostId });
    editingPostId = null;
}

let replyTarget = null;

function replyToComment(commentId, level, postId) {
    if (!currentUser) {
        alert('请先登录');
        return;
    }
    
    replyTarget = { commentId, level, postId };
    const content = prompt('请输入回复内容：');
    if (content && content.trim()) {
        submitReply(content.trim());
    }
}

async function submitReply(content) {
    if (!replyTarget) return;
    
    const result = await api.createComment({
        post_id: replyTarget.postId,
        parent_id: replyTarget.commentId,
        level: replyTarget.level,
        content,
    });
    
    if (result.error) {
        alert(result.error);
        return;
    }
    
    if (result.needs_moderation) {
        alert('回复已提交，审核通过后显示');
    } else {
        alert('回复成功，+2积分！');
        currentUser.points += 2;
        updateNav();
    }
    
    replyTarget = null;
    router.navigate('/post', { id: replyTarget ? replyTarget.postId : 0 });
}

async function submitComment(postId) {
    const content = document.getElementById('comment-content').value.trim();
    if (!content) {
        alert('请输入评论内容');
        return;
    }
    
    const result = await api.createComment({
        post_id: postId,
        parent_id: 0,
        level: 1,
        content,
    });
    
    if (result.error) {
        alert(result.error);
        return;
    }
    
    if (result.needs_moderation) {
        alert('评论已提交，审核通过后显示');
    } else {
        alert('评论成功，+2积分！');
        currentUser.points += 2;
        updateNav();
    }
    
    router.navigate('/post', { id: postId });
}

async function likeComment(commentId) {
    if (!currentUser) {
        alert('请先登录');
        return;
    }
    
    await api.likeComment(commentId);
    router.navigate('/post', { id: currentPostId() });
}

function currentPostId() {
    const match = window.location.hash.match(/post.*id[^}]*(\d+)/);
    return match ? parseInt(match[1]) : 0;
}

async function toggleTop(postId) {
    await api.toggleTop(postId);
    router.navigate('/post', { id: postId });
}

async function toggleEssence(postId) {
    await api.toggleEssence(postId);
    router.navigate('/post', { id: postId });
}

function reportPost(postId) {
    if (!currentUser) {
        alert('请先登录');
        return;
    }
    
    const reason = prompt('请输入举报原因：');
    if (reason) {
        api.report({ post_id: postId, reason });
        alert('举报已提交');
    }
}

function reportComment(commentId) {
    if (!currentUser) {
        alert('请先登录');
        return;
    }
    
    const reason = prompt('请输入举报原因：');
    if (reason) {
        api.report({ comment_id: commentId, reason });
        alert('举报已提交');
    }
}

function renderProfile() {
    if (!currentUser) {
        router.navigate('/');
        return;
    }
    
    const main = document.getElementById('main');
    main.innerHTML = `
        <div class="card">
            <div class="user-profile">
                <div class="user-avatar-large">${currentUser.username[0].toUpperCase()}</div>
                <div>
                    <h2>${currentUser.username}</h2>
                    <div class="points-badge" style="display: inline-block; margin-top: 10px;">⭐ ${currentUser.points} 积分</div>
                </div>
            </div>
            <div class="user-stats">
                <div class="stat-card">
                    <div class="stat-number">${currentUser.points}</div>
                    <div class="stat-label">总积分</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${Math.floor(currentUser.points / 5)}</div>
                    <div class="stat-label">发帖数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${currentUser.is_admin ? '✅' : '❌'}</div>
                    <div class="stat-label">管理员</div>
                </div>
            </div>
        </div>
    `;
}

async function renderAdmin() {
    if (!currentUser || !currentUser.is_admin) {
        router.navigate('/');
        return;
    }
    
    const moderateList = await api.getModerateList();
    const reports = await api.getReports();
    
    const main = document.getElementById('main');
    main.innerHTML = `
        <div class="card">
            <h2>🔧 管理后台</h2>
            <div class="admin-tab">
                <button class="active" onclick="switchAdminTab('moderate')">待审核 (${moderateList.length})</button>
                <button onclick="switchAdminTab('reports')">举报处理 (${reports.length})</button>
            </div>
            
            <div id="moderate-tab">
                ${moderateList.length ? moderateList.map(item => `
                    <div class="moderate-item">
                        <strong>${item.type === 'post' ? '帖子' : '评论'}</strong> - ${item.username}
                        <p>${item.content || item.title}</p>
                        <div class="moderate-actions">
                            <button class="btn btn-primary" onclick="approveItem('${item.type}', ${item.id})">✅ 通过</button>
                        </div>
                    </div>
                `).join('') : '<p style="color: #888;">暂无待审核内容</p>'}
            </div>
            
            <div id="reports-tab" style="display: none;">
                ${reports.length ? reports.map(r => `
                    <div class="moderate-item">
                        <strong>举报</strong> - ${r.username}
                        <p>原因: ${r.reason}</p>
                        <p style="color: #888; font-size: 13px;">${formatTime(r.created_at)}</p>
                    </div>
                `).join('') : '<p style="color: #888;">暂无举报</p>'}
            </div>
        </div>
    `;
}

function switchAdminTab(tab) {
    document.querySelectorAll('.admin-tab button').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');
    
    document.getElementById('moderate-tab').style.display = tab === 'moderate' ? 'block' : 'none';
    document.getElementById('reports-tab').style.display = tab === 'reports' ? 'block' : 'none';
}

async function approveItem(type, id) {
    await api.approveItem(type, id);
    router.navigate('/admin');
}

async function renderSearch() {
    const query = new URLSearchParams(window.location.search).get('q') || '';
    const results = await api.search(query);
    
    const main = document.getElementById('main');
    main.innerHTML = `
        <div class="card search-results">
            <h2>🔍 搜索结果: "${query}"</h2>
            
            <div class="search-section">
                <h4>📝 帖子</h4>
                ${results.posts && results.posts.length ? results.posts.map(p => `
                    <div class="post-item" onclick="router.navigate('/post', {id: ${p.id}})">
                        <div class="post-title">${escapeHtml(p.title)}</div>
                        <div class="post-meta">
                            <span>👤 ${p.username}</span>
                            <span>🕐 ${formatTime(p.created_at)}</span>
                        </div>
                    </div>
                `).join('') : '<p style="color: #888;">无相关帖子</p>'}
            </div>
            
            <div class="search-section">
                <h4>💬 评论</h4>
                ${results.comments && results.comments.length ? results.comments.map(c => `
                    <div class="post-item" onclick="router.navigate('/post', {id: ${c.post_id}})">
                        <div class="post-title">${escapeHtml(c.content).substring(0, 100)}...</div>
                        <div class="post-meta">
                            <span>👤 ${c.username}</span>
                            <span>📎 ${c.post_title}</span>
                        </div>
                    </div>
                `).join('') : '<p style="color: #888;">无相关评论</p>'}
            </div>
        </div>
    `;
}

function handleSearch() {
    const query = document.getElementById('search-input').value.trim();
    if (query) {
        router.navigate('/search');
        renderSearch(query);
    }
}

function showLoginModal() {
    document.getElementById('modal').style.display = 'flex';
    document.getElementById('modal-body').innerHTML = `
        <h2>🔐 登录</h2>
        <div class="form-group">
            <label>用户名</label>
            <input type="text" id="login-username" placeholder="请输入用户名">
        </div>
        <div class="form-group">
            <label>密码</label>
            <input type="password" id="login-password" placeholder="请输入密码">
        </div>
        <button class="btn btn-primary" onclick="doLogin()">登录</button>
        <p style="margin-top: 15px; color: #888; font-size: 13px;">
            默认管理员: admin / admin123
        </p>
    `;
}

function showRegisterModal() {
    document.getElementById('modal').style.display = 'flex';
    document.getElementById('modal-body').innerHTML = `
        <h2>📝 注册</h2>
        <div class="form-group">
            <label>用户名</label>
            <input type="text" id="register-username" placeholder="请输入用户名">
        </div>
        <div class="form-group">
            <label>密码</label>
            <input type="password" id="register-password" placeholder="请输入密码">
        </div>
        <button class="btn btn-primary" onclick="doRegister()">注册</button>
    `;
}

function closeModal() {
    document.getElementById('modal').style.display = 'none';
}

async function doLogin() {
    const username = document.getElementById('login-username').value;
    const password = document.getElementById('login-password').value;
    
    const result = await api.login(username, password);
    if (result.error) {
        alert(result.error);
        return;
    }
    
    currentUser = result.user;
    closeModal();
    updateNav();
    router.navigate('/');
}

async function doRegister() {
    const username = document.getElementById('register-username').value;
    const password = document.getElementById('register-password').value;
    
    const result = await api.register(username, password);
    if (result.error) {
        alert(result.error);
        return;
    }
    
    alert('注册成功，请登录');
    showLoginModal();
}

async function handleLogout() {
    await api.logout();
    currentUser = null;
    updateNav();
    router.navigate('/');
}

function formatTime(dateStr) {
    const date = new Date(dateStr);
    const now = new Date();
    const diff = now - date;
    
    if (diff < 60000) return '刚刚';
    if (diff < 3600000) return Math.floor(diff / 60000) + '分钟前';
    if (diff < 86400000) return Math.floor(diff / 3600000) + '小时前';
    if (diff < 604800000) return Math.floor(diff / 86400000) + '天前';
    
    return date.toLocaleDateString();
}

init();
