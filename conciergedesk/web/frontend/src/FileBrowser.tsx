import { useEffect, useState } from "react";
import { marked } from "marked";
import { api, type FileContent, type FileNode } from "./api";

function KIND_ICON(kind?: string): string {
  switch (kind) {
    case "markdown": return "📝";
    case "html": return "🌐";
    case "text": return "📄";
    default: return "📦";
  }
}

function TreeNode({
  node,
  depth,
  selectedPath,
  onSelect,
}: {
  node: FileNode;
  depth: number;
  selectedPath: string | null;
  onSelect: (path: string) => void;
}) {
  const [open, setOpen] = useState(true);
  const indent = { paddingLeft: `${depth * 14 + 6}px` };

  if (node.type === "dir") {
    return (
      <div>
        <div className="file-row dir" style={indent} onClick={() => setOpen((o) => !o)}>
          <span>{open ? "📂" : "📁"}</span> {node.name}
        </div>
        {open && node.children?.map((c) => (
          <TreeNode key={c.path} node={c} depth={depth + 1} selectedPath={selectedPath} onSelect={onSelect} />
        ))}
      </div>
    );
  }
  return (
    <div
      className={`file-row ${selectedPath === node.path ? "active" : ""}`}
      style={indent}
      onClick={() => onSelect(node.path)}
    >
      <span>{KIND_ICON(node.kind)}</span> {node.name}
    </div>
  );
}

function FilePreview({ staffName, path }: { staffName: string; path: string }) {
  const [content, setContent] = useState<FileContent | null>(null);

  useEffect(() => {
    setContent(null);
    api.staffFileContent(staffName, path).then(setContent).catch(() => setContent(null));
  }, [staffName, path]);

  if (!content) return <div className="empty-state">Loading…</div>;

  if (content.kind === "binary" || content.content === null) {
    return <div className="empty-state">Preview not available for this file ({content.size} bytes).</div>;
  }
  if (content.kind === "markdown") {
    return <div className="md-preview" dangerouslySetInnerHTML={{ __html: marked.parse(content.content) as string }} />;
  }
  if (content.kind === "html") {
    return <iframe className="html-preview" srcDoc={content.content} sandbox="" title={path} />;
  }
  return <pre className="text-preview">{content.content}</pre>;
}

export default function FileBrowser({ staffName }: { staffName: string }) {
  const [tree, setTree] = useState<FileNode[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    setTree(null);
    setSelected(null);
    api.staffFiles(staffName).then((r) => setTree(r.tree)).catch(() => setTree([]));
  }, [staffName]);

  return (
    <div className="file-browser-wrap">
      <div className="file-browser-toolbar">
        <button className="ghost-btn" onClick={() => api.openStaffFiles(staffName).catch(() => {})}>
          📂 Open in Explorer
        </button>
      </div>
      {tree === null ? (
        <div className="empty-state">Loading…</div>
      ) : tree.length === 0 ? (
        <div className="empty-state">No files yet — anything this agent writes lands here (Obsidian-vault-compatible).</div>
      ) : (
        <div className="file-browser">
          <div className="file-tree">
            {tree.map((n) => (
              <TreeNode key={n.path} node={n} depth={0} selectedPath={selected} onSelect={setSelected} />
            ))}
          </div>
          <div className="file-content">
            {selected ? <FilePreview staffName={staffName} path={selected} /> : <div className="empty-state">Select a file</div>}
          </div>
        </div>
      )}
    </div>
  );
}
