function parseMarkdown(text) {
    if (!text) return '';
    
    text = escapeHtml(text);
    
    text = text.replace(/^### (.*$)/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.*$)/gm, '<h2>$1</h2>');
    text = text.replace(/^# (.*$)/gm, '<h1>$1</h1>');
    
    text = text.replace(/\*\*\*(.*?)\*\*\*/g, '<strong><em>$1</em></strong>');
    text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/\*(.*?)\*/g, '<em>$1</em>');
    
    text = text.replace(/`(.*?)`/g, '<code>$1</code>');
    
    text = text.replace(/```([\s\S]*?)```/g, '<pre>$1</pre>');
    
    text = text.replace(/^\> (.*$)/gm, '<blockquote>$1</blockquote>');
    
    text = text.replace(/^\- (.*$)/gm, '<ul><li>$1</li></ul>');
    text = text.replace(/^\d+\. (.*$)/gm, '<ol><li>$1</li></ol>');
    
    text = text.replace(/\[([^\]]*)\]\(([^)]*)\)/g, '<a href="$2" target="_blank">$1</a>');
    
    text = text.replace(/\n\n/g, '</p><p>');
    text = text.replace(/^(.+)$/gm, '<p>$1</p>');
    
    text = text.replace(/<\/ul>\n<ul>/g, '');
    text = text.replace(/<\/ol>\n<ol>/g, '');
    text = text.replace(/<\/blockquote>\n<blockquote>/g, '<br>');
    
    return text;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
