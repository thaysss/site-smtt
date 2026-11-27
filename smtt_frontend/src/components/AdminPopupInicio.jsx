import { useEffect, useRef, useState } from 'react';
import api from '../services/api';
import { PopupInicioModal, urlImagemPopup } from './PopupInicio';
import './AdminPopupInicio.css';

export default function AdminPopupInicio() {
  const [config, setConfig] = useState(null);
  const [imagem, setImagem] = useState(null);
  const [imagemLocal, setImagemLocal] = useState('');
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [preview, setPreview] = useState(false);
  const arquivoRef = useRef(null);

  const carregar = () => {
    setErro('');
    api.get('/admin/popup-inicio').then(({ data }) => setConfig(data))
      .catch(() => setErro('Não foi possível carregar o popup. Tente novamente.'));
  };
  useEffect(() => { carregar(); }, []);
  useEffect(() => {
    if (!imagem) return;
    const url = URL.createObjectURL(imagem);
    setImagemLocal(url);
    return () => URL.revokeObjectURL(url);
  }, [imagem]);

  const salvar = async (event) => {
    event.preventDefault();
    setErro('');
    setSucesso('');
    setSalvando(true);
    const form = new FormData();
    form.append('titulo', config.titulo);
    form.append('link_url', config.link_url);
    form.append('ativo', String(config.ativo));
    if (imagem) form.append('imagem', imagem);
    try {
      const { data } = await api.put('/admin/popup-inicio', form);
      setConfig(data);
      setImagem(null);
      setImagemLocal('');
      arquivoRef.current.value = '';
      setSucesso(data.ativo ? 'Popup salvo e ativo na página inicial.' : 'Popup salvo. A exibição está desativada.');
    } catch (error) {
      setErro(error.response?.data?.erro || 'Não foi possível salvar. Tente novamente.');
    } finally { setSalvando(false); }
  };
  const popup = config && { ...config, imagem_url: imagemLocal || config.imagem_url };

  return <section className="admin-popup-inicio">
    <header><span>COMUNICAÇÃO</span><h1>Popup da página inicial</h1><p>Publique uma imagem de aviso, campanha ou informação importante para quem acessar o site.</p></header>
    {erro && <div role="alert" className="admin-popup-error">{erro}</div>}
    {sucesso && <div role="status" className="admin-popup-success">{sucesso}</div>}
    {!config ? <button type="button" onClick={carregar}>{erro ? 'Tentar novamente' : 'Carregando…'}</button> :
      <div className="admin-popup-grid">
        <form onSubmit={salvar}>
          <fieldset disabled={salvando}>
            <h2>Conteúdo do aviso</h2>
            <label htmlFor="popup-titulo">Descrição da imagem</label>
            <input id="popup-titulo" required maxLength={255} value={config.titulo} onChange={(e) => { setSucesso(''); setConfig({ ...config, titulo: e.target.value }); }} placeholder="Ex.: Inscrições abertas para transporte escolar" />
            <small>Descreva a informação do banner para quem utiliza leitor de tela.</small>
            <label htmlFor="popup-imagem">Imagem do popup</label>
            <input ref={arquivoRef} id="popup-imagem" type="file" accept="image/png,image/jpeg" required={config.ativo && !config.imagem_url} onChange={(e) => { setSucesso(''); setImagem(e.target.files[0] || null); setImagemLocal(''); }} />
            <small>PNG ou JPG. Use uma arte legível também no celular. A imagem será exibida inteira, sem cortes.</small>
            <label htmlFor="popup-link">Link ao clicar na imagem (opcional)</label>
            <input id="popup-link" type="url" maxLength={2048} value={config.link_url} placeholder="https://" onChange={(e) => { setSucesso(''); setConfig({ ...config, link_url: e.target.value }); }} />
            <label className="admin-popup-toggle"><input type="checkbox" checked={config.ativo} onChange={(e) => { setSucesso(''); setConfig({ ...config, ativo: e.target.checked }); }} /> Exibir popup na página inicial</label>
            <p>O aviso aparece ao acessar a página inicial e pode ser fechado pelo visitante.</p>
            <button type="submit">{salvando ? 'Salvando…' : 'Salvar popup'}</button>
          </fieldset>
        </form>
        <aside><h2>Prévia da imagem</h2>
          {popup.imagem_url ? <img src={urlImagemPopup(popup.imagem_url)} alt={config.titulo || 'Prévia do popup'} /> : <div className="admin-popup-empty">Envie uma imagem para visualizar o aviso.</div>}
          <button type="button" disabled={!popup.imagem_url || salvando} onClick={() => setPreview(true)}>Visualizar popup</button>
          <p>A prévia inclui as alterações ainda não salvas.</p>
        </aside>
      </div>}
    {preview && <PopupInicioModal popup={popup} onClose={() => setPreview(false)} />}
  </section>;
}
