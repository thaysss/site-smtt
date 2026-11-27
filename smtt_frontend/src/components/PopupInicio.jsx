import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import api from '../services/api';
import './PopupInicio.css';

export const urlImagemPopup = (url) => {
  if (!url) return '';
  if (/^(https?:|blob:)/i.test(url)) return url;
  return `${api.defaults.baseURL?.replace(/\/api\/?$/, '') || ''}${url}`;
};

export function PopupInicioModal({ popup, onClose }) {
  const dialog = useRef(null);
  useEffect(() => {
    const element = dialog.current;
    const previousFocus = document.activeElement;
    const overflow = document.body.style.overflow;
    element.showModal();
    document.body.style.overflow = 'hidden';
    return () => {
      element.close();
      document.body.style.overflow = overflow;
      previousFocus?.focus?.();
    };
  }, []);

  const imagem = <img src={urlImagemPopup(popup.imagem_url)} alt={popup.titulo} onError={onClose} />;
  const linkValido = /^https?:\/\//i.test(popup.link_url || '');
  return createPortal(
    <dialog ref={dialog} className="popup-inicio-dialog" aria-label={popup.titulo}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div className="popup-inicio-frame">
        <button type="button" className="popup-inicio-close" onClick={onClose} aria-label="Fechar aviso" autoFocus>×</button>
        {linkValido ? <a href={popup.link_url} target="_blank" rel="noopener noreferrer" aria-label={`${popup.titulo} (abre em nova aba)`}>{imagem}</a> : imagem}
      </div>
    </dialog>, document.body,
  );
}

export default function PopupInicio() {
  const [popup, setPopup] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    api.get('/public/popup-inicio', { signal: controller.signal })
      .then(({ data }) => { if (data?.ativo && data.imagem_url) setPopup(data); })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  return popup ? <PopupInicioModal popup={popup} onClose={() => setPopup(null)} /> : null;
}
