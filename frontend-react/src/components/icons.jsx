const P = ({ d, size = 18, fill }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={fill || "none"} stroke="currentColor"
       strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
);
export const Star = (p) => <P {...p} fill="currentColor" d="M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z" />;
export const Plus = (p) => <P {...p} d="M12 5v14M5 12h14" />;
export const Send = (p) => <P {...p} d="M22 2L11 13M22 2l-7 20-4-9-9-4z" />;
export const Mic = (p) => <P {...p} d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM19 10v2a7 7 0 0 1-14 0v-2M12 19v3" />;
export const Stop = (p) => <P {...p} fill="currentColor" d="M6 6h12v12H6z" />;
export const Clip = (p) => <P {...p} d="M21 11l-9 9a6 6 0 0 1-8.5-8.5l9-9a4 4 0 0 1 5.7 5.7l-9 9a2 2 0 0 1-2.8-2.8l8.3-8.3" />;
export const Copy = (p) => <P {...p} d="M9 9h11v11H9zM5 15V4h11" />;
export const Refresh = (p) => <P {...p} d="M21 12a9 9 0 1 1-3-6.7L21 8M21 3v5h-5" />;
export const Speaker = (p) => <P {...p} d="M11 5L6 9H2v6h4l5 4zM15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" />;
export const Mute = (p) => <P {...p} d="M11 5L6 9H2v6h4l5 4zM22 9l-6 6M16 9l6 6" />;
export const Trash = (p) => <P {...p} d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" />;
export const Edit = (p) => <P {...p} d="M4 20h4L20 8l-4-4L4 16zM14 6l4 4" />;
export const Menu = (p) => <P {...p} d="M3 6h18M3 12h18M3 18h18" />;
export const Gear = (p) => <P {...p} d="M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />;
export const Chat = (p) => <P {...p} d="M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-6.4A8 8 0 1 1 21 12z" />;
export const Code = (p) => <P {...p} d="M16 18l6-6-6-6M8 6l-6 6 6 6" />;
export const Cap = (p) => <P {...p} d="M22 10L12 5 2 10l10 5zM6 12v5c3 2 9 2 12 0v-5" />;
export const Image = (p) => <P {...p} d="M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 6M8.5 9.5h.01" />;
export const Logout = (p) => <P {...p} d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" />;
export const Close = (p) => <P {...p} d="M18 6L6 18M6 6l12 12" />;
export const Search = (p) => <P {...p} d="M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3" />;
export const Download = (p) => <P {...p} d="M12 3v12M7 10l5 5 5-5M4 21h16" />;
export const File = (p) => <P {...p} d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9zM14 3v6h6" />;
