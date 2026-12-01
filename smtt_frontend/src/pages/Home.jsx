import { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api from '../services/api';
import './Home.css';
import PopupInicio from '../components/PopupInicio';

const servicosPublicos = [
  { nome: 'Solicitar alvará', rota: '/solicitacao-alvara', descricao: 'Emissão e renovação para permissionários' },
  { nome: 'Solicitar autorização para evento', rota: '/solicitacao-evento', descricao: 'Interdição parcial ou total de vias' },
  { nome: 'Consultar multas', rota: '/login', descricao: 'Acesso pelo Painel do Cidadão' },
  { nome: 'Apresentar defesa de autuação', rota: '/contestacao-multa', descricao: 'Defesa, recurso ou indicação de condutor' },
];

function Home() {
  const navigate = useNavigate();

  // Estados de UI (Slider, Menu, Scroll)
  const [currentSlide, setCurrentSlide] = useState(0);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [showTopBtn, setShowTopBtn] = useState(false);
  const [isSearchOpen, setIsSearchOpen] = useState(false);

  // Estados de Acessibilidade e Modais
  const [altoContraste, setAltoContraste] = useState(() => localStorage.getItem('altoContraste') === 'true');
  const [modalConteudo, setModalConteudo] = useState(null);
  const [servicoIndisponivel, setServicoIndisponivel] = useState('');
  const modalRef = useRef(null);

  const [activeHeroTab, setActiveHeroTab] = useState('avisos'); // 'placa' ou 'avisos'

  // Estados de Dados (Busca, Alertas e Notícias)
  const [alertas, setAlertas] = useState([]);
  const [placaBusca, setPlacaBusca] = useState('');
  const [resultadoBusca, setResultadoBusca] = useState(null);
  const [buscando, setBuscando] = useState(false);
  const [noticias, setNoticias] = useState([]);
  const [carregandoAlertas, setCarregandoAlertas] = useState(true);
  const [carregandoNoticias, setCarregandoNoticias] = useState(true);
  const [erroAlertas, setErroAlertas] = useState(false);
  const [erroNoticias, setErroNoticias] = useState(false);
  const [erroConsulta, setErroConsulta] = useState(false);

  // Efeito do Modo Alto Contraste (Acessibilidade)
  useEffect(() => {
    if (altoContraste) {
      document.body.classList.add('alto-contraste');
    } else {
      document.body.classList.remove('alto-contraste');
    }
    localStorage.setItem('altoContraste', altoContraste);
  }, [altoContraste]);

  useEffect(() => {
    if (!modalConteudo) return undefined;
    const elementoAnterior = document.activeElement;
    const fecharComEscape = (event) => {
      if (event.key === 'Escape') setModalConteudo(null);
    };
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', fecharComEscape);
    requestAnimationFrame(() => modalRef.current?.focus());
    return () => {
      document.body.style.overflow = '';
      document.removeEventListener('keydown', fecharComEscape);
      elementoAnterior?.focus?.();
    };
  }, [modalConteudo]);

  // Efeito de Scroll (Botão Topo)
  useEffect(() => {
    const handleScroll = () => {
      setShowTopBtn(window.scrollY > 500);
    };
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  // Carregar Alertas e Notícias da API
  const carregarDados = async () => {
    setCarregandoAlertas(true);
    setCarregandoNoticias(true);
    setErroAlertas(false);
    setErroNoticias(false);
    await Promise.allSettled([
      api.get('/public/alertas')
        .then(({ data }) => setAlertas(data))
        .catch(() => setErroAlertas(true))
        .finally(() => setCarregandoAlertas(false)),
      api.get('/public/noticias', { params: { pagina: 1, limite: 3 } })
        .then(({ data }) => setNoticias(data.itens))
        .catch(() => setErroNoticias(true))
        .finally(() => setCarregandoNoticias(false)),
    ]);
  };

  useEffect(() => {
    void Promise.resolve().then(carregarDados);
  }, []);

  // Função de Buscar Placa
  const handleBuscarPlaca = async (e) => {
    e.preventDefault();
    setErroConsulta(false);
    setBuscando(true);
    setResultadoBusca(null);
    try {
      const response = await api.post('/public/consulta-placa', { placa: placaBusca });
      setResultadoBusca(response.data);
    } catch {
      setErroConsulta(true);
    } finally {
      setBuscando(false);
    }
  };

  // Funções para serviços indisponíveis temporariamente
  const handleServicoBreve = (nomeServico) => {
    setServicoIndisponivel(nomeServico);
    setModalConteudo('servico-breve');
  };

  return (
    <div id="top" className="home-page font-sans text-gray-800 bg-[#f8fafc] flex flex-col min-h-screen">
      <PopupInicio />

      {/* Redesigned Accessibility / Top Bar */}
      <div className="bg-[#0b1c3e] text-white text-xs py-2 px-4 sm:px-6 lg:px-8 flex justify-between items-center border-b border-white/5">
        <div className="flex items-center space-x-4">
          <span className="text-white/80">
            Bem Vindo à <strong className="text-white font-semibold">Superintendência Municipal de Transportes e Trânsito de Propriá</strong>
          </span>
        </div>
        <div className="flex items-center space-x-4">
          {/* Social Icons */}
          <a href="https://www.instagram.com/smttpropria?utm_source=ig_web_button_share_sheet&igsh=ZDNlZDc0MzIxNw==" target="_blank" rel="noopener noreferrer" className="hover:text-secondary-500 transition-colors">
            <i className="fa-brands fa-instagram text-sm"></i>
          </a>
          <span className="text-white/20">|</span>
          <button
            onClick={() => setAltoContraste(!altoContraste)}
            className="hover:text-secondary-500 focus:outline-none flex items-center gap-1.5 transition-colors"
          >
            <i className="fa-solid fa-circle-half-stroke"></i> Alto Contraste
          </button>
        </div>
      </div>

      {/* Redesigned Main Navigation */}
      <header className="bg-white/95 backdrop-blur-md border-b border-slate-200/60 sticky top-0 z-50 transition-all duration-300">
        <div className="max-w-8xl mx-auto px-4 sm:px-10 lg:px-10">
          <div className="flex justify-between items-center h-20">
            {/* Logo */}
            <div className="flex-shrink-0 flex items-center">
              <a href="#" onClick={(e) => { e.preventDefault(); navigate('/'); }} className="flex items-center gap-2 hover:opacity-90 transition-opacity">
                <img src="/vc.png" alt="Logo SMTT" className="h-16 w-auto object-contain" />
              </a>
            </div>

            {/* Desktop Menu */}
            <nav className="hidden lg:flex items-center text-sm font-bold tracking-wider text-slate-800 font-sans">

              {/* HOME */}
              <a
                href="#"
                onClick={(e) => { e.preventDefault(); navigate('/'); }}
                className="relative px-4 py-2 text-primary-900 border-b-2 border-primary-900 hover:text-primary-650 transition-colors duration-300"
              >
                HOME
              </a>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* MENU (Dropdown) */}
              <div className="relative group">
                <button className="flex items-center gap-1 py-2 px-4 hover:text-primary-650 focus:outline-none">
                  MENU <i className="fa-solid fa-chevron-down text-[9px] transition-transform duration-300 group-hover:rotate-180"></i>
                </button>
                <div className="absolute left-0 mt-2 w-60 bg-white border border-slate-150 rounded-xl shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-300 z-50 p-1.5 text-left normal-case font-medium">
                  <a href="https://www.propria.se.gov.br/orgao/autarquia/superintend%C3%AAncia-municipal-de-transporte-e-tr%C3%A2nsito" target="_blank" rel="noopener noreferrer" className="block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Sobre a SMTT</a>
                  
                </div>
              </div>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* NOTÍCIAS (Dropdown) */}
              <div className="relative group">
                <button onClick={() => navigate('/noticias')} className="flex items-center gap-1 py-2 px-4 hover:text-primary-650 focus:outline-none">
                  NOTÍCIAS <i className="fa-solid fa-chevron-down text-[9px] transition-transform duration-300 group-hover:rotate-180"></i>
                </button>
                <div className="absolute left-0 mt-2 w-60 bg-white border border-slate-150 rounded-xl shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-300 z-50 p-1.5 text-left normal-case font-medium">
                  <button onClick={() => navigate('/noticias')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Portal de Notícias</button>
                  <a href="#noticias" className="block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Últimas Notícias</a>
                </div>
              </div>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* SERVIÇOS (Dropdown) */}
              <div className="relative group">
                <button className="flex items-center gap-1 py-2 px-4 hover:text-primary-650 focus:outline-none">
                  SERVIÇOS <i className="fa-solid fa-chevron-down text-[9px] transition-transform duration-300 group-hover:rotate-180"></i>
                </button>
                <div className="absolute left-0 mt-2 w-68 bg-white border border-slate-150 rounded-xl shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-300 z-50 p-1.5 text-left normal-case font-medium">
                  <button onClick={() => navigate('/login')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Consulta de Multas</button>
                  <button onClick={() => navigate('/contestacao-multa')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Defesa de Autuação</button>
                  <button onClick={() => navigate('/solicitacao-alvara')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Alvará & Permissionário</button>
                  <button onClick={() => navigate('/solicitacao-evento')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Solicitação para Eventos</button>
                  <button onClick={() => navigate('/consultar')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Consulta de Protocolo</button>
                </div>
              </div>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* LEGISLAÇÃO (Dropdown) */}
              <div className="relative group">
                <button className="flex items-center gap-1 py-2 px-4 hover:text-primary-650 focus:outline-none">
                  LEGISLAÇÃO <i className="fa-solid fa-chevron-down text-[9px] transition-transform duration-300 group-hover:rotate-180"></i>
                </button>
                <div className="absolute left-0 mt-2 w-60 bg-white border border-slate-150 rounded-xl shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-300 z-50 p-1.5 text-left normal-case font-medium">
                  <button onClick={() => setModalConteudo('legislacao')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Leis & Resoluções</button>
                </div>
              </div>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* OUTROS (Dropdown) */}
              <div className="relative group">
                <button className="flex items-center gap-1 py-2 px-4 hover:text-primary-650 focus:outline-none">
                  OUTROS <i className="fa-solid fa-chevron-down text-[9px] transition-transform duration-300 group-hover:rotate-180"></i>
                </button>
                <div className="absolute right-0 mt-2 w-60 bg-white border border-slate-150 rounded-xl shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-300 z-50 p-1.5 text-left normal-case font-medium">
                  
                  <button onClick={() => setModalConteudo('ouvidoria')} className="w-full text-left block px-4 py-2.5 text-sm text-slate-700 hover:bg-primary-50 hover:text-primary-700 rounded-lg transition-all font-medium">Ouvidoria Digital</button>
                </div>
              </div>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* CONTATO */}
              <a
                href="#"
                onClick={(e) => { e.preventDefault(); navigate('/fale-conosco'); }}
                className="relative px-4 py-2 text-slate-700 hover:text-primary-650 transition-colors duration-300"
              >
                CONTATO
              </a>

              <span className="text-gray-300 px-3 select-none">/</span>

              {/* BUSCAR */}
              <div className="relative">
                <button
                  onClick={() => setIsSearchOpen(!isSearchOpen)}
                  className="flex items-center gap-1.5 py-2 px-4 hover:text-primary-650 focus:outline-none uppercase"
                >
                  <i className="fa-solid fa-search text-sm"></i> BUSCAR
                </button>
                {isSearchOpen && (
                  <div className="absolute right-0 mt-2 w-72 bg-white border border-slate-150 rounded-xl shadow-xl p-3 z-50 normal-case font-medium">
                    <form onSubmit={(e) => {
                      e.preventDefault();
                      const query = e.target.searchQuery.value.trim();
                      if (query) {
                        if (/^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$/i.test(query)) {
                          navigate('/login');
                        } else {
                          navigate(`/noticias?q=${encodeURIComponent(query)}`);
                        }
                        setIsSearchOpen(false);
                      }
                    }} className="flex gap-2">
                      <input
                        type="text"
                        name="searchQuery"
                        placeholder="Buscar placa ou notícias..."
                        className="w-full text-sm px-3 py-2 border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
                        autoFocus
                      />
                      <button type="submit" className="bg-primary-900 text-white px-3 py-2 rounded-lg text-sm hover:bg-primary-950">
                        Ir
                      </button>
                    </form>
                  </div>
                )}
              </div>

            </nav>

            {/* Mobile menu button */}
            <div className="lg:hidden flex items-center">
              <button id="mobile-menu-btn" aria-label="Abrir menu" aria-expanded={isMobileMenuOpen} aria-controls="mobile-menu" onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)} className="text-gray-700 hover:text-primary-600 focus:outline-none focus:bg-primary-50 p-2 rounded-xl transition-colors">
                <i className={`fa-solid ${isMobileMenuOpen ? 'fa-xmark' : 'fa-bars'} text-2xl`}></i>
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Menu Drawer Panel */}
        <div id="mobile-menu" className={`lg:hidden fixed inset-0 z-40 transition-all duration-300 ${isMobileMenuOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'}`}>
          {/* Backdrop */}
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm transition-opacity duration-300" onClick={() => setIsMobileMenuOpen(false)}></div>
          {/* Drawer Content */}
          <div className={`absolute top-0 right-0 w-80 max-w-sm h-full bg-white shadow-2xl flex flex-col p-6 transition-transform duration-300 transform ${isMobileMenuOpen ? 'translate-x-0' : 'translate-x-full'}`}>
            <div className="flex justify-between items-center pb-6 border-b border-gray-100">
              <img src="/vc.png" alt="Logo SMTT" className="h-10 w-auto object-contain" />
              <button onClick={() => setIsMobileMenuOpen(false)} className="text-gray-500 hover:text-primary-600 p-2 bg-gray-100 hover:bg-primary-50 rounded-full transition-all">
                <i className="fa-solid fa-xmark text-lg"></i>
              </button>
            </div>
            <nav className="flex flex-col space-y-3.5 mt-8 overflow-y-auto pr-1">
              <a href="#" onClick={(e) => { e.preventDefault(); setIsMobileMenuOpen(false); }} className="px-4 py-3 rounded-xl font-bold text-primary-600 bg-primary-50 flex items-center gap-3 transition-colors">
                <i className="fa-solid fa-house"></i> Início
              </a>
              <div className="px-4 pt-2 text-[11px] font-bold text-gray-400 uppercase tracking-wider">Institucional</div>
              <a href="https://www.propria.se.gov.br/orgao/autarquia/superintend%C3%AAncia-municipal-de-transporte-e-tr%C3%A2nsito" target="_blank" rel="noopener noreferrer" onClick={() => setIsMobileMenuOpen(false)} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3">
                <i className="fa-solid fa-circle-info text-gray-400 w-5"></i> Sobre a SMTT
              </a>
              
              <button onClick={() => { setIsMobileMenuOpen(false); setModalConteudo('legislacao'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-gavel text-gray-400 w-5"></i> Legislação
              </button>

              <div className="px-4 pt-2 text-[11px] font-bold text-gray-400 uppercase tracking-wider">Serviços</div>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/login'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-magnifying-glass text-gray-400 w-5"></i> Consulta de Multas
              </button>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/contestacao-multa'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-file-signature text-gray-400 w-5"></i> Defesa de Autuação
              </button>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/solicitacao-alvara'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-id-card text-gray-400 w-5"></i> Alvará & Permissionário
              </button>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/solicitacao-evento'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-calendar-day text-gray-400 w-5"></i> Solicitação para Eventos
              </button>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/consultar'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-clipboard-list text-gray-400 w-5"></i> Consulta de Protocolo
              </button>

              <div className="px-4 pt-2 text-[11px] font-bold text-gray-400 uppercase tracking-wider">Outros</div>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/noticias'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-newspaper text-gray-400 w-5"></i> Notícias
              </button>
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/fale-conosco'); }} className="px-4 py-2.5 rounded-xl font-medium text-gray-700 hover:bg-gray-50 hover:text-primary-600 transition-all flex items-center gap-3 text-left">
                <i className="fa-solid fa-phone text-gray-400 w-5"></i> Contato (Fale Conosco)
              </button>
            </nav>
            <div className="mt-auto pt-6 border-t border-gray-100">
              <button onClick={() => { setIsMobileMenuOpen(false); navigate('/login'); }} className="w-full bg-secondary-500 hover:bg-secondary-600 text-white py-3 rounded-xl font-bold shadow-lg hover:shadow-secondary-500/20 active:scale-[0.98] transition-all flex items-center justify-center gap-2">
                <i className="fa-solid fa-laptop"></i> Serviços Online
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main id="main-content" className="flex-grow">

        {/* Hero Section with slider background */}
        <section className="home-hero relative bg-primary-900 text-white overflow-hidden min-h-[550px] lg:min-h-[620px] flex items-center border-b border-primary-950">

          {/* Background Slide 1 */}
          <div className={`absolute inset-0 transition-all duration-[1500ms] ease-in-out ${currentSlide === 0 ? 'opacity-100 scale-100 z-10' : 'opacity-0 scale-105 pointer-events-none z-0'}`}>
            <img src="/propria.png" alt="Trânsito da cidade" className="w-full h-full object-cover object-center" />
            
          </div>

          {/* Background Slide 2 */}
          <div className={`absolute inset-0 transition-all duration-[1500ms] ease-in-out ${currentSlide === 1 ? 'opacity-100 scale-100 z-10' : 'opacity-0 scale-105 pointer-events-none z-0'}`}>
            <img src="/propri.png" alt="Transporte público" className="w-full h-full object-cover object-center" />
            
          </div>

          <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 flex flex-col lg:flex-row items-center z-20 w-full gap-12 lg:gap-8">
            {/* Text Content Block */}
            <div className={`${currentSlide === 0 ? 'hidden' : 'flex'} lg:w-1/2 lg:pr-6 text-center lg:text-left flex-col justify-center mb-8 lg:mb-0`} key={currentSlide}>
              {currentSlide === 0 ? (
                <div className="animate-fadeInUp">
                  
                  <h2 className="text-4xl md:text-5xl lg:text-6xl font-jakarta font-extrabold tracking-tight mb-6 leading-[1.1] text-[#12345B]">
                    No trânsito,<br />
                    <span className="text-secondary-500">escolha a vida.</span>
                  </h2>
                  <p className="text-base md:text-lg text-[#4B6480] mb-8 max-w-xl mx-auto lg:mx-0 font-normal leading-relaxed">
                    Paz no trânsito começa por você. Respeite os limites de velocidade e
                    proteja a vida de quem caminha pelas faixas de pedestres.
                  </p>
                </div>
              ) : (
                <div className="animate-fadeInUp">
                  
                  <h2 className="text-4xl md:text-5xl lg:text-6xl font-jakarta font-extrabold tracking-tight mb-6 leading-[1.1] text-white">
                    SMTT Ativa<br />
                    <span className="text-secondary-500">no Trânsito de Propriá.</span>
                  </h2>
                  <p className="text-base md:text-lg text-primary-100 mb-8 max-w-xl mx-auto lg:mx-0 font-light leading-relaxed">
                    Fiscalização constante e planejamento urbano inteligente para assegurar vias fluidas, sinalizadas e seguras a todos os cidadãos.
                  </p>
                </div>
              )}
              <div className="flex flex-col sm:flex-row gap-4 justify-center lg:justify-start">
                <a href="#servicos" className="bg-secondary-500 hover:bg-secondary-600 text-primary-950 px-8 py-3.5 rounded-xl font-bold shadow-lg hover:shadow-secondary-500/20 transition-all duration-300 hover:-translate-y-0.5 text-center text-sm">
                  Acessar Serviços
                </a>
                <a
                  href="https://www.propria.se.gov.br/orgao/autarquia/superintend%C3%AAncia-municipal-de-transporte-e-tr%C3%A2nsito"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="
                    bg-[#12365D]
                    border border-[#12365D]
                    text-white
                    hover:bg-[#0B2949]
                    hover:border-[#0B2949]
                    px-8 py-3.5
                    rounded-xl
                    font-bold
                    shadow-md
                    hover:shadow-lg
                    transition-all duration-300
                    hover:-translate-y-0.5
                    text-center text-sm
                  "
                >
                  Conheça a SMTT
                </a>
              </div>
            </div>

            <div className="home-consulta">
              <div className="home-consulta-card">
                <div className="home-consulta-tabs" role="tablist" aria-label="Informações de trânsito">
                  {['avisos', 'placa'].map((tab, index, tabs) => (
                    <button key={tab} type="button" role="tab" id={`tab-${tab}`}
                      aria-controls={`painel-${tab}`} aria-selected={activeHeroTab === tab}
                      tabIndex={activeHeroTab === tab ? 0 : -1}
                      onClick={() => setActiveHeroTab(tab)}
                      onKeyDown={(event) => {
                        const destinos = { ArrowLeft: 1 - index, ArrowRight: 1 - index, Home: 0, End: 1 };
                        if (!(event.key in destinos)) return;
                        event.preventDefault();
                        const destino = destinos[event.key];
                        setActiveHeroTab(tabs[destino]);
                        event.currentTarget.parentElement.children[destino].focus();
                      }}>
                      <i aria-hidden="true" className={`fa-solid ${tab === 'avisos' ? 'fa-road' : 'fa-car-side'}`} />
                      {tab === 'avisos' ? 'Avisos de trânsito' : 'Consultar veículo'}
                      {tab === 'avisos' && !erroAlertas && !carregandoAlertas && alertas.length > 0 && <span>({alertas.length})</span>}
                    </button>
                  ))}
                </div>
                <div className="home-consulta-body">
                  {activeHeroTab === 'placa' ? (
                    <div id="painel-placa" role="tabpanel" aria-labelledby="tab-placa">
                      <form onSubmit={handleBuscarPlaca} className="home-placa-form">
                        <label htmlFor="placa-busca">Placa do veículo</label>
                        <p id="placa-ajuda">Consulte infrações registradas na SMTT de Propriá.</p>
                        <input id="placa-busca" type="text" value={placaBusca}
                          placeholder="ABC1D23" aria-describedby="placa-ajuda" required
                          pattern="[A-Z0-9]{7}" title="Informe as sete letras e números da placa."
                          autoCapitalize="characters" spellCheck={false} readOnly={buscando}
                          onChange={(event) => {
                            setPlacaBusca(event.target.value.toUpperCase().replace(/[-\s]/g, '').slice(0, 7));
                            setResultadoBusca(null);
                            setErroConsulta(false);
                          }} />
                        <button type="submit" disabled={buscando}>{buscando ? 'Consultando…' : 'Consultar placa'}</button>
                      </form>
                      {erroConsulta && <p className="home-consulta-error" role="alert">A consulta está indisponível. Tente novamente em instantes.</p>}
                      {resultadoBusca && (
                        <div role="status" className={`mt-5 p-4 rounded-xl border ${resultadoBusca.tem_multas ? 'bg-amber-50 border-amber-200 text-amber-900' : 'bg-emerald-50 border-emerald-200 text-emerald-900'} animate-fadeInUp`}>
                          <div className="flex items-start gap-3">
                            <div className={`p-2 rounded-lg border flex-shrink-0 ${resultadoBusca.tem_multas ? 'bg-amber-100 border-amber-200 text-amber-700' : 'bg-emerald-100 border-emerald-200 text-emerald-700'}`}>
                              <i className={`fa-solid ${resultadoBusca.tem_multas ? 'fa-triangle-exclamation' : 'fa-circle-check'} text-sm`}></i>
                            </div>
                            <div className="flex-grow text-left">
                              <h4 className="font-bold text-base text-slate-900">
                                {resultadoBusca.tem_multas ? 'Registro de Infrações' : 'Nenhuma infração encontrada'}
                              </h4>
                              <p className="text-base mt-1.5 text-slate-600 leading-normal font-medium">{resultadoBusca.mensagem}</p>
                              {resultadoBusca.tem_multas && (
                                <button
                                  onClick={() => navigate('/login')}
                                  className="mt-3.5 bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold py-2 px-3 rounded-lg shadow-md transition-colors flex items-center justify-center gap-1.5 w-full"
                                >
                                  <i className="fa-solid fa-right-to-bracket text-[10px]"></i> Acessar Painel do Cidadão
                                </button>
                              )}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div id="painel-avisos" role="tabpanel" aria-labelledby="tab-avisos" className="animate-fadeIn">
                      {erroAlertas ? (
                        <div className="text-center py-8 text-slate-600" role="alert">
                          <i className="fa-solid fa-triangle-exclamation text-2xl text-amber-500 mb-3"></i>
                          <p className="font-bold text-sm">Não foi possível carregar os alertas.</p>
                          <button type="button" onClick={carregarDados} className="home-avisos-retry">Tentar novamente</button>
                        </div>
                      ) : carregandoAlertas ? (
                        <div className="text-center py-8 text-slate-500" role="status">Carregando alertas…</div>
                      ) : alertas.length === 0 ? (
                        <div className="text-center py-8 text-slate-500">
                          <div className="w-14 h-14 bg-emerald-50 text-emerald-500 rounded-full flex items-center justify-center mx-auto mb-4 border border-emerald-200">
                            <i className="fa-solid fa-circle-check text-2xl"></i>
                          </div>
                          <p className="font-bold text-slate-800 text-sm">Nenhum aviso publicado</p>
                          <p className="text-xs text-slate-500 mt-2 max-w-[240px] mx-auto leading-relaxed">Não há alertas de obras, desvios ou interdições de trânsito em Propriá no momento.</p>
                        </div>
                      ) : (
                        <div className="space-y-3.5 max-h-[290px] overflow-y-auto pr-1 scrollbar-thin">
                          {alertas.map((alerta, index) => {
                            const descLow = (alerta.descricao || '').toLowerCase();
                            const ruaLow = (alerta.rua_bairro || '').toLowerCase();

                            let cardBg = 'bg-red-50 border-red-200 text-red-900';
                            let iconBg = 'bg-red-100 text-red-600 border-red-200';
                            let iconClass = 'fa-road-barrier';

                            if (descLow.includes('acidente') || descLow.includes('perigo') || descLow.includes('colisão') || ruaLow.includes('perigo')) {
                              cardBg = 'bg-amber-50 border-amber-200 text-amber-900';
                              iconBg = 'bg-amber-100 text-amber-600 border-amber-200';
                              iconClass = 'fa-triangle-exclamation';
                            } else if (descLow.includes('evento') || descLow.includes('festa') || descLow.includes('desvio') || descLow.includes('procissão')) {
                              cardBg = 'bg-blue-50 border-blue-200 text-blue-900';
                              iconBg = 'bg-blue-100 text-blue-600 border-blue-200';
                              iconClass = 'fa-route';
                            }

                            return (
                              <div
                                key={alerta.id || index}
                                className={`p-4 border rounded-xl flex gap-3.5 items-start ${cardBg} transition-all duration-300 hover:scale-[1.01]`}
                              >
                                <div className={`${iconBg} p-2.5 rounded-xl border flex-shrink-0 flex items-center justify-center`}>
                                  <i className={`fa-solid ${iconClass} text-sm`}></i>
                                </div>
                                <div className="flex-grow">
                                  <h4 className="font-bold text-base text-slate-900 leading-snug">{alerta.rua_bairro}</h4>
                                  <p className="text-base text-slate-600 mt-1.5 leading-relaxed">{alerta.descricao}</p>
                                  {alerta.interdicao_inicio && alerta.interdicao_fim && <p className="text-base text-slate-700 mt-2 font-semibold">Interdição: {alerta.interdicao_inicio} até {alerta.interdicao_fim} (horário de Brasília)</p>}
                                  {alerta.data_inicio && (
                                    <span className="text-sm text-slate-600 block mt-2.5 tabular-nums">
                                      <i className="fa-regular fa-clock mr-1"></i> Publicado em: {alerta.data_inicio}h
                                    </span>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Slider Dots */}
          <div className="absolute bottom-6 left-1/2 transform -translate-x-1/2 flex gap-3.5 z-30">
            <button onClick={() => setCurrentSlide(0)} className={`w-3.5 h-1.5 rounded-full transition-all duration-300 ${currentSlide === 0 ? 'bg-secondary-500 w-7' : 'bg-white/45'}`} aria-label="Slide 1"></button>
            <button onClick={() => setCurrentSlide(1)} className={`w-3.5 h-1.5 rounded-full transition-all duration-300 ${currentSlide === 1 ? 'bg-secondary-500 w-7' : 'bg-white/45'}`} aria-label="Slide 2"></button>
          </div>
        </section>

        <section id="servicos" aria-labelledby="titulo-servicos">
          <div className="home-service-directory">
            <div className="home-service-intro">
              <h1 id="titulo-servicos">Serviços de trânsito de Propriá</h1>
              <p>Já fez uma solicitação à SMTT? Use o número do protocolo para acompanhar o andamento.</p>
              <Link className="home-protocol-link" to="/consultar">Consultar protocolo <span aria-hidden="true">→</span></Link>
            </div>
            <ul className="home-service-list">
              {servicosPublicos.map(({ nome, rota, descricao }) => (
                <li key={rota}>
                  <Link to={rota}>
                    <strong>{nome}</strong>
                    <span>{descricao}</span>
                  </Link>
                </li>
              ))}
              <li>
                <button type="button" onClick={() => handleServicoBreve('Cartão Idoso/PCD')}>
                  <strong>Cartão Idoso/PCD</strong>
                  <span>Credencial de estacionamento · Em breve</span>
                </button>
              </li>
            </ul>
          </div>
        </section>

        {/* Notícias Section */}
        <section id="noticias" className="py-20 bg-white border-t border-slate-100">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex justify-between items-end mb-12">
              <div>
                <h2 className="text-3xl font-jakarta font-extrabold text-slate-900">Últimas Notícias</h2>
                <div className="h-1 w-16 bg-secondary-500 mt-3 rounded-full"></div>
              </div>
              <a
                href="/noticias"
                onClick={(e) => { e.preventDefault(); navigate('/noticias'); }}
                className="hidden sm:inline-flex items-center gap-1.5 text-primary-600 hover:text-primary-800 font-bold text-sm transition-colors"
              >
                Ver mais notícias <i className="fa-solid fa-arrow-right text-[10px]"></i>
              </a>
            </div>

            {erroNoticias ? (
              <div className="text-center py-16 text-slate-500 bg-amber-50 rounded-2xl border border-amber-200" role="alert">
                <i className="fa-solid fa-triangle-exclamation text-4xl mb-3 text-amber-500"></i>
                <p className="text-sm font-bold">Não foi possível carregar as notícias.</p>
                <button type="button" onClick={carregarDados} className="mt-3 text-sm font-bold text-primary-600 hover:underline">Tentar novamente</button>
              </div>
            ) : carregandoNoticias ? (
              <div className="text-center py-16 text-slate-500 bg-slate-50 rounded-2xl border border-slate-200" role="status">
                <i className="fa-solid fa-circle-notch fa-spin text-3xl mb-3"></i>
                <p className="text-sm font-medium">Carregando notícias…</p>
              </div>
            ) : noticias.length === 0 ? (
              <div className="text-center py-16 text-slate-400 bg-slate-50 rounded-2xl border border-dashed border-slate-200">
                <i className="fa-solid fa-newspaper text-4xl mb-3 text-slate-300"></i>
                <p className="text-sm font-medium">Nenhuma notícia publicada recentemente.</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
                {noticias.map((item) => {
                  const apiBaseUrl = api.defaults.baseURL?.replace(/\/api\/?$/, '') || '';
                  const imageSrc = item.imagem_url
                    ? (item.imagem_url.startsWith('http') ? item.imagem_url : `${apiBaseUrl}${item.imagem_url}`)
                    : '';

                  const getPlaceholderIcon = (categoria) => {
                    switch (categoria) {
                      case 'Educação': return 'fa-graduation-cap text-blue-400';
                      case 'Mobilidade': return 'fa-bicycle text-green-400';
                      case 'Infraestrutura': return 'fa-traffic-light text-yellow-500';
                      case 'Comunicados': return 'fa-bullhorn text-red-400';
                      default: return 'fa-newspaper text-gray-400';
                    }
                  };

                  const getPlaceholderBg = (categoria) => {
                    switch (categoria) {
                      case 'Educação': return 'bg-blue-50/50';
                      case 'Mobilidade': return 'bg-green-50/50';
                      case 'Infraestrutura': return 'bg-yellow-50/50';
                      case 'Comunicados': return 'bg-red-50/50';
                      default: return 'bg-gray-55';
                    }
                  };

                  const getCategoriaBadgeColor = (categoria) => {
                    switch (categoria) {
                      case 'Educação': return 'bg-blue-600 text-white';
                      case 'Mobilidade': return 'bg-emerald-600 text-white';
                      case 'Infraestrutura': return 'bg-secondary-500 text-primary-950';
                      case 'Comunicados': return 'bg-red-650 text-white';
                      default: return 'bg-slate-600 text-white';
                    }
                  };

                  return (
                    <article
                      key={item.id}
                      onClick={() => navigate(`/noticias/${item.id}`)}
                      className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden hover:shadow-xl hover:shadow-slate-200/50 hover:border-slate-200/60 -translate-y-0.5 hover:-translate-y-1.5 transition-all duration-300 group flex flex-col h-full cursor-pointer"
                    >
                      <div className="h-52 overflow-hidden relative shrink-0">
                        {imageSrc ? (
                          <img
                            src={imageSrc}
                            alt={item.titulo}
                            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700 ease-out"
                          />
                        ) : (
                          <div className={`w-full h-full ${getPlaceholderBg(item.categoria)} flex items-center justify-center group-hover:scale-105 transition-transform duration-700 ease-out`}>
                            <i className={`fa-solid ${getPlaceholderIcon(item.categoria)} text-5xl`}></i>
                          </div>
                        )}
                        <div className={`absolute top-4 left-4 text-xs font-bold px-3 py-1.5 rounded-lg uppercase tracking-wider shadow-sm z-10 ${getCategoriaBadgeColor(item.categoria)}`}>
                          {item.categoria}
                        </div>
                        <div className="absolute inset-0 bg-gradient-to-t from-slate-900/40 via-transparent to-transparent opacity-60 group-hover:opacity-80 transition-opacity duration-300"></div>
                      </div>
                      <div className="p-6 flex-1 flex flex-col justify-between">
                        <div>
                          <span className="text-sm text-slate-600 mb-2.5 block tabular-nums">
                            <i className="fa-regular fa-calendar mr-1.5"></i> {item.criado_em?.split(' ')[0]}
                          </span>
                          <h3 className="text-lg font-bold text-slate-800 mb-3 group-hover:text-primary-600 transition-colors line-clamp-2 leading-snug">
                            {item.titulo}
                          </h3>
                          {item.subtitulo && (
                            <p className="text-slate-600 text-base mb-4 line-clamp-2 leading-relaxed">
                              {item.subtitulo}
                            </p>
                          )}
                        </div>
                        <span className="text-primary-600 font-bold text-sm hover:text-primary-800 flex items-center gap-1.5 mt-4 transition-colors">
                          Ler matéria completa <i className="fa-solid fa-arrow-right text-[9px] transition-transform duration-300 group-hover:translate-x-1"></i>
                        </span>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
            <div className="mt-8 text-center sm:hidden">
              <a
                href="/noticias"
                onClick={(e) => { e.preventDefault(); navigate('/noticias'); }}
                className="inline-flex items-center gap-1 text-primary-600 hover:text-primary-800 font-bold text-sm"
              >
                Ver todas as notícias <i className="fa-solid fa-arrow-right text-[10px]"></i>
              </a>
            </div>
          </div>
        </section>

        

        {/* FAQ / Dúvidas Frequentes Section */}
        



      </main>

      {/* Footer */}
      <footer id="contato" className="home-footer">
        <div className="home-footer-container">

          <div className="home-footer-main">

            {/* Marca */}
            <div className="home-footer-brand">
              <a
                href="/"
                className="home-footer-logo"
                aria-label="SMTT Propriá — início"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/');
                }}
              >
                <img src="/vc.png" alt="SMTT Propriá" />
              </a>

              <p className="home-footer-description">
                Trabalhando pela segurança viária e pela mobilidade de todos os cidadãos.
              </p>

              <div className="home-footer-socials">
                <a
                  href="https://www.instagram.com/smttpropria/"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Instagram da SMTT Propriá"
                >
                  <i className="fa-brands fa-instagram" aria-hidden="true"></i>
                </a>
              </div>

              <span className="home-footer-social-label">
                Acompanhe nossas redes
              </span>


            </div>

            {/* Acesso rápido */}
            <nav
              aria-label="Links úteis do rodapé"
              className="home-footer-links"
            >
              <h3>Acesso rápido</h3>

              <a
                href="/login"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/login');
                }}
              >
                <span>
                  <i className="fa-solid fa-user"></i>
                  Painel do Cidadão
                </span>

                <i className="fa-solid fa-chevron-right home-footer-arrow"></i>
              </a>

              <a
                href="/consultar"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/consultar');
                }}
              >
                <span>
                  <i className="fa-regular fa-file-lines"></i>
                  Consultar protocolo
                </span>

                <i className="fa-solid fa-chevron-right home-footer-arrow"></i>
              </a>

              <a
                href="/fale-conosco"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/fale-conosco');
                }}
              >
                <span>
                  <i className="fa-solid fa-headset"></i>
                  Ouvidoria SMTT
                </span>

                <i className="fa-solid fa-chevron-right home-footer-arrow"></i>
              </a>

              <a
                href="https://www.propria.se.gov.br/"
                target="_blank"
                rel="noopener noreferrer"
              >
                <span>
                  <i className="fa-solid fa-building"></i>
                  Portal da Prefeitura
                </span>

                <i className="fa-solid fa-arrow-up-right-from-square home-footer-arrow"></i>
              </a>

              
            </nav>

            {/* Atendimento */}
            <div className="home-footer-contact">
              <h3>Atendimento</h3>

              <address>
                <div className="home-footer-contact-row">
                  <div className="home-footer-contact-icon">
                    <i className="fa-solid fa-location-dot" aria-hidden="true"></i>
                  </div>

                  <div>
                    <p>
                      <a
                        href="https://maps.app.goo.gl/hKUQCpSY8B2c8kpq5"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Avenida João Barbosa Pôrto, 1829
                        <br />
                        Propriá – SE · CEP 49900-000
                      </a>
                    </p>
                                
                  </div>
                </div>

                <div className="home-footer-contact-row">
                  <div className="home-footer-contact-icon">
                    <i className="fa-solid fa-phone" aria-hidden="true"></i>
                  </div>

                  <div className="home-footer-phone-numbers">
                    <a href="tel:+5579996654115">(79) 99665-4115</a>
                    <a href="tel:153">153</a>
                    <a href="tel:+557933221919">3322-1919</a>
                  </div>
                </div>
                

                <div className="home-footer-contact-row">
                  <div className="home-footer-contact-icon">
                    <i className="fa-regular fa-envelope" aria-hidden="true"></i>
                  </div>

                  <a href="mailto:smtt@propria.se.gov.br">
                    smtt@propria.se.gov.br
                  </a>
                </div>

                <div className="home-footer-contact-row">
                  <div className="home-footer-contact-icon">
                    <i className="fa-regular fa-clock" aria-hidden="true"></i>
                  </div>

                  <p>Seg a Sex, 07h às 13h</p>
                </div>
              </address>
            </div>

            {/* Fale com a SMTT */}
            <div className="home-footer-action">
              <h3>Fale com a SMTT</h3>

              <p>
                Dúvidas, sugestões ou solicitações?
                <br />
                Estamos à disposição para te atender.
              </p>

              <a
                className="home-footer-cta"
                href="/fale-conosco"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/fale-conosco');
                }}
              >
                Entrar em contato

                <i className="fa-solid fa-arrow-right" aria-hidden="true"></i>
              </a>

            </div>

          </div>

          {/* Parte inferior */}
          <div className="home-footer-bottom">
            <p>
              © {new Date().getFullYear()} SMTT Propriá. Governo Municipal.
              Todos os direitos reservados.
            </p>

            <nav aria-label="Informações legais">
              <a
                href="/privacidade"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/privacidade');
                }}
              >
                Privacidade
              </a>

              <span className="home-footer-divider"></span>

              <a
                href="/termos"
                onClick={(e) => {
                  e.preventDefault();
                  navigate('/termos');
                }}
              >
                Termos de uso
              </a>

              <span className="home-footer-divider"></span>

              <a href="#conteudo">
                Acessibilidade
              </a>
            </nav>

            <div className="home-footer-prefeitura">
              <a
                href="https://www.propria.se.gov.br/"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Portal da Prefeitura de Propriá"
              >
                <img src="/prefe.jpg" alt="Prefeitura de Propriá" />
              </a>
              
            </div>
          </div>

        </div>
      </footer>

      {/* BOTÃO VOLTAR AO TOPO */}
      <button
        onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
        className={`fixed bottom-6 right-6 z-50 bg-primary-600 hover:bg-primary-700 text-white w-12 h-12 rounded-full flex items-center justify-center shadow-xl transition-all duration-300 ${showTopBtn ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4 pointer-events-none'}`}
        aria-label="Voltar ao topo"
      >
        <i className="fa-solid fa-arrow-up"></i>
      </button>

      {/* Modal Institucional / Acessos */}
      {modalConteudo && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm transition-all duration-300" onMouseDown={(event) => { if (event.target === event.currentTarget) setModalConteudo(null); }}>
          <div ref={modalRef} role="dialog" aria-modal="true" aria-labelledby="modal-titulo" tabIndex={-1} className="bg-white rounded-2xl max-w-lg w-full overflow-hidden border border-gray-150 shadow-2xl relative transition-transform duration-300 transform scale-100">
            {/* Modal header border */}
            <div className="absolute top-0 left-0 w-full h-1.5 bg-gradient-to-r from-primary-600 to-secondary-500"></div>

            <div className="p-6 md:p-8">
              {/* Modal Close Button */}
              <button
                onClick={() => setModalConteudo(null)}
                className="absolute top-4 right-4 text-gray-400 hover:text-gray-600 focus:outline-none focus:ring-2 focus:ring-primary-500 rounded-full w-8 h-8 flex items-center justify-center bg-gray-100 transition-colors"
                title="Fechar"
                aria-label="Fechar janela"
              >
                <i className="fa-solid fa-xmark text-sm"></i>
              </button>

              {modalConteudo === 'sobre' && (
                <div>
                  <h3 id="modal-titulo" className="text-xl font-bold text-gray-900 mb-4 flex items-center gap-2">
                    <i className="fa-solid fa-circle-info text-primary-600"></i> Sobre a SMTT
                  </h3>
                  <div className="text-gray-600 text-sm space-y-4 leading-relaxed">
                    <p>
                      A <strong>Superintendência Municipal de Transportes e Trânsito (SMTT)</strong> de Propriá/SE é o órgão executivo de trânsito e rodoviário do município.
                    </p>
                    <p>
                      Nossa missão é planejar, projetar, regulamentar e fiscalizar o trânsito de Propriá, garantindo a segurança viária de motoristas e pedestres, além de gerenciar a fluidez e a mobilidade urbana da cidade.
                    </p>
                    <p>
                      Atuamos ativamente na educação para o trânsito, engenharia de tráfego, sinalização viária e atendimento a ocorrências e eventos nas vias públicas municipais.
                    </p>
                  </div>
                </div>
              )}

              {modalConteudo === 'legislacao' && (
                <div>
                  <h3 id="modal-titulo" className="text-xl font-bold text-gray-900 mb-4 flex items-center gap-2">
                    <i className="fa-solid fa-gavel text-primary-600"></i> Legislação e Resoluções
                  </h3>
                  <div className="text-gray-600 text-sm space-y-4 leading-relaxed">
                    <p>
                      A SMTT atua sob as diretrizes do <strong>Código de Trânsito Brasileiro (CTB)</strong>, das resoluções do CONTRAN, CONTRAND e das regulamentações e decretos municipais de Propriá/SE.
                    </p>
                    <p>
                      Esta seção servirá em breve como repositório online das resoluções internas da SMTT, decretos de interdições regulares, portarias de nomeação de agentes e editais de trânsito.
                    </p>
                    <p className="bg-amber-50 text-amber-800 p-3 rounded-lg border border-amber-100 font-medium text-xs">
                      <i className="fa-solid fa-clock mr-1"></i> A base digital de leis e portarias municipais de trânsito está em fase de catalogação e estará disponível em breve no portal público.
                    </p>
                  </div>
                </div>
              )}

              

              {modalConteudo === 'ouvidoria' && (
                <div>
                  <h3 id="modal-titulo" className="text-xl font-bold text-gray-900 mb-4 flex items-center gap-2">
                    <i className="fa-solid fa-comments text-primary-600"></i> Ouvidoria SMTT
                  </h3>
                  <div className="text-gray-600 text-sm space-y-4 leading-relaxed">
                    <p>
                      A Ouvidoria é o canal direto de comunicação entre o cidadão e a SMTT de Propriá/SE para sugestões, reclamações, elogios ou denúncias.
                    </p>
                    <p>
                      Você pode entrar em contato conosco das seguintes maneiras:
                    </p>
                    <div className="bg-gray-50 p-4 rounded-xl border border-gray-150 space-y-2.5 text-xs">
                      <div className="flex items-center gap-2">
                        <i className="fa-solid fa-phone text-secondary-500 w-5"></i>
                        <span>Telefone: <strong>(79) 99665-4115</strong> (Segunda a Sexta, das 07h às 13h)</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <i className="fa-solid fa-envelope text-secondary-500 w-5"></i>
                        <span>E-mail: <strong>smtt@propria.se.gov.br</strong></span>
                      </div>
                      <div className="flex items-start gap-2">
                        <i className="fa-solid fa-location-dot text-secondary-500 w-5 mt-0.5"></i>
                        <span>Presencialmente: Avenida João Barbosa Pôrto, 1829, Propriá/SE.</span>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {modalConteudo === 'servico-breve' && (
                <div>
                  <h3 id="modal-titulo" className="text-xl font-bold text-gray-900 mb-4 flex items-center gap-2">
                    <i className="fa-solid fa-laptop text-primary-600"></i> Serviço em Breve
                  </h3>
                  <div className="text-gray-600 text-sm space-y-4 leading-relaxed">
                    <p>
                      O serviço online de <strong>{servicoIndisponivel}</strong> está sendo integrado ao nosso portal de serviços da SMTT de Propriá.
                    </p>
                    <p>
                      Para realizar este atendimento imediatamente, dirija-se presencialmente à sede da SMTT Propriá (Avenida João Barbosa Pôrto, 1829) munido dos seguintes documentos:
                    </p>
                    <ul className="list-disc pl-5 space-y-1 text-xs">
                      <li>Documento de Identidade oficial com foto (RG/CNH);</li>
                      <li>Comprovante de residência atualizado no município;</li>
                      <li>Laudo médico ou credenciais de comprovação (para PCD/Idoso se aplicável).</li>
                    </ul>
                  </div>
                </div>
              )}

              <div className="flex justify-end mt-6 pt-4 border-t border-gray-100">
                <button
                  onClick={() => setModalConteudo(null)}
                  className="bg-primary-600 hover:bg-primary-700 text-white font-bold py-2.5 px-6 rounded-xl shadow transition-colors text-sm"
                >
                  Fechar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

export default Home;
