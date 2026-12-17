import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react';
import AdminRegistrosSection from './AdminRegistrosSection';

const MENU_WIDTH = 190;

// Editar e Excluir ficam dentro de "Mais ações" para que a exclusão
// não fique ao lado do botão principal da linha e não seja clicada por engano.
export default function AdminRegistroActions({ category, id, onSaved, onEdit }) {
  const [target, setTarget] = useState(null);
  const [menu, setMenu] = useState(null);
  const trigger = useRef(null);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!menu) return undefined;
    const closeOnOutside = (event) => {
      if (menuRef.current?.contains(event.target) || trigger.current?.contains(event.target)) return;
      setMenu(null);
    };
    const closeOnKey = (event) => {
      if (event.key !== 'Escape') return;
      setMenu(null);
      trigger.current?.focus();
    };
    const closeOnScroll = () => setMenu(null);
    document.addEventListener('mousedown', closeOnOutside);
    document.addEventListener('keydown', closeOnKey);
    window.addEventListener('resize', closeOnScroll);
    document.addEventListener('scroll', closeOnScroll, true);
    menuRef.current?.querySelector('button')?.focus();
    return () => {
      document.removeEventListener('mousedown', closeOnOutside);
      document.removeEventListener('keydown', closeOnKey);
      window.removeEventListener('resize', closeOnScroll);
      document.removeEventListener('scroll', closeOnScroll, true);
    };
  }, [menu]);

  const toggleMenu = (event) => {
    event.stopPropagation();
    if (menu) {
      setMenu(null);
      return;
    }
    const rect = event.currentTarget.getBoundingClientRect();
    const left = Math.max(8, Math.min(rect.right - MENU_WIDTH, window.innerWidth - MENU_WIDTH - 8));
    const abreParaCima = rect.bottom + 110 > window.innerHeight;
    setMenu(abreParaCima ? { left, bottom: window.innerHeight - rect.top + 6 } : { left, top: rect.bottom + 6 });
  };

  const choose = (event, action) => {
    event.stopPropagation();
    setMenu(null);
    if (action === 'edit' && onEdit) {
      onEdit();
      return;
    }
    setTarget({ category, id, action });
  };

  const close = () => {
    setTarget(null);
    trigger.current?.focus();
  };

  return <>
    <span className="admin-record-actions">
      <button
        type="button"
        ref={trigger}
        className={`admin-record-more ${menu ? 'is-open' : ''}`}
        aria-label={`Mais ações do registro ${id}`}
        aria-haspopup="menu"
        aria-expanded={Boolean(menu)}
        title="Mais ações"
        onClick={toggleMenu}
      >
        <MoreHorizontal size={18} />
      </button>
    </span>
    {menu && createPortal(
      <div ref={menuRef} role="menu" className="admin-record-menu" style={{ ...menu, width: MENU_WIDTH }} onClick={(event) => event.stopPropagation()}>
        <button type="button" role="menuitem" onClick={(event) => choose(event, 'edit')}><Pencil size={15} />Editar registro</button>
        <button type="button" role="menuitem" className="is-danger" onClick={(event) => choose(event, 'delete')}><Trash2 size={15} />Excluir registro</button>
      </div>,
      document.body,
    )}
    {target && createPortal(<AdminRegistrosSection target={target} onClose={close} onSaved={onSaved} />, document.body)}
  </>;
}
