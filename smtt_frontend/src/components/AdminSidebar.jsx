import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AppWindow, CalendarDays, ChevronLeft, ChevronRight, Database,
  FilePenLine, FolderOpen, History, IdCard, ListChecks, LogOut, Menu, Newspaper,
  Search, TrafficCone, X, LayoutDashboard, UserPlus, MessagesSquare,
} from 'lucide-react';
import { canAccessAdmin, getAdminPerfil } from '../utils/adminPermissions';

const menuItems = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, isTab: false, group: 'inicio' },
  { id: 'recursos', label: 'Recursos', icon: FolderOpen, isTab: true, group: 'atendimento' },
  { id: 'eventos', label: 'Eventos', icon: CalendarDays, isTab: true, group: 'atendimento' },
  { id: 'alvaras', label: 'Alvarás', icon: IdCard, isTab: true, group: 'atendimento' },
  { id: 'ouvidoria', label: 'Ouvidoria', icon: MessagesSquare, isTab: true, group: 'atendimento' },
  { id: 'lancar-infracao', label: 'Lançar AIT', icon: FilePenLine, isTab: false, group: 'fiscalizacao' },
  { id: 'infracoes', label: 'Infrações lançadas', icon: ListChecks, isTab: true, group: 'fiscalizacao' },
  { id: 'alertas', label: 'Avisos de interdição', icon: TrafficCone, isTab: false, group: 'fiscalizacao' },
  { id: 'noticias', label: 'Notícias', icon: Newspaper, isTab: true, group: 'site' },
  { id: 'popup-inicio', label: 'Popup da página inicial', icon: AppWindow, isTab: true, group: 'site' },
  { id: 'usuarios', label: 'Servidores', icon: UserPlus, isTab: false, group: 'administracao' },
  { id: 'logs', label: 'Logs de atividades', icon: History, isTab: false, group: 'administracao' },
  { id: 'registros', label: 'Editar e excluir', icon: Database, isTab: true, group: 'administracao' },
];

const menuGroups = [
  { id: 'inicio', label: '' },
  { id: 'atendimento', label: 'Atendimento ao cidadão' },
  { id: 'fiscalizacao', label: 'Fiscalização' },
  { id: 'site', label: 'Site' },
  { id: 'administracao', label: 'Administração' },
];

function AdminSidebar({ activeItem, onTabChange }) {
  const navigate = useNavigate();
  const adminNome = localStorage.getItem('adminNome') || 'Administrador';
  const adminCargo = localStorage.getItem('adminCargo') || '';
  const [isCollapsed, setIsCollapsed] = useState(
    () => localStorage.getItem('adminSidebarCollapsed') === 'true',
  );
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    if (!isMobileOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') setIsMobileOpen(false);
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isMobileOpen]);

  const toggleCollapse = () => {
    const nextValue = !isCollapsed;
    setIsCollapsed(nextValue);
    localStorage.setItem('adminSidebarCollapsed', String(nextValue));
  };

  const handleLogout = () => {
    if (!window.confirm('Deseja realmente encerrar a sessão?')) return;
    localStorage.removeItem('adminToken');
    localStorage.removeItem('adminNome');
    localStorage.removeItem('adminCargo');
    localStorage.removeItem('adminPerfil');
    navigate('/admin/login');
  };

  const handleItemClick = (item) => {
    if (item.id === 'dashboard') {
      navigate('/admin/dashboard');
    } else if (item.isTab) {
      localStorage.setItem('adminMenuAtivo', item.id);
      if (onTabChange) onTabChange(item.id);
      else navigate('/admin/painel');
    } else if (item.id === 'lancar-infracao') {
      navigate('/admin/infracoes');
    } else if (item.id === 'alertas') {
      navigate('/admin/alertas');
    } else if (item.id === 'usuarios') {
      navigate('/admin/usuarios');
    } else if (item.id === 'logs') {
      navigate('/admin/logs');
    }
    setIsMobileOpen(false);
  };

  const filteredItems = menuItems.map((item) => item.id === 'eventos' && getAdminPerfil() === 'agente_transito' ? { ...item, label: 'Calendário de eventos' } : item).filter((item) =>
    canAccessAdmin(item.id)
    && item.label.toLocaleLowerCase('pt-BR').includes(searchQuery.toLocaleLowerCase('pt-BR')),
  );

  return (
    <>
      <header className="admin-mobile-bar">
        <div className="admin-brand admin-brand--mobile">
          <img src="/SMTT.png" alt="SMTT Propriá" />
          <div>
            <strong>SMTT Propriá</strong>
            <span>Gestão administrativa</span>
          </div>
        </div>
        <button type="button" onClick={() => setIsMobileOpen(true)} aria-label="Abrir menu administrativo" aria-expanded={isMobileOpen} aria-controls="admin-navigation">
          <Menu size={22} />
        </button>
      </header>

      {isMobileOpen && (
        <button type="button" className="admin-sidebar-backdrop" onClick={() => setIsMobileOpen(false)} aria-label="Fechar menu administrativo" />
      )}

      <aside id="admin-navigation" className={`admin-sidebar ${isCollapsed ? 'is-collapsed' : ''} ${isMobileOpen ? 'is-mobile-open' : ''}`}>
        <button type="button" className="admin-sidebar-close" onClick={() => setIsMobileOpen(false)} aria-label="Fechar menu">
          <X size={20} />
        </button>

        <button type="button" className="admin-sidebar-collapse" onClick={toggleCollapse} title={isCollapsed ? 'Expandir menu' : 'Recolher menu'} aria-label={isCollapsed ? 'Expandir menu' : 'Recolher menu'}>
          {isCollapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
        </button>

        <div className="admin-brand">
          <img src="/SMTT.png" alt="SMTT Propriá" />
          <div className="admin-sidebar-copy">
            <strong>SMTT Propriá</strong>
            <span>Gestão administrativa</span>
          </div>
        </div>



        <div className="admin-menu-search">
          <Search size={16} />
          <input type="search" placeholder="Buscar no menu" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} aria-label="Buscar no menu administrativo" />
        </div>

        <nav className="admin-menu" aria-label="Navegação administrativa">
          {menuGroups.map((group) => {
            const items = filteredItems.filter((item) => item.group === group.id);
            if (items.length === 0) return null;
            return (
              <div key={group.id} className="admin-menu-group" role="group" aria-label={group.label || 'Início'}>
                {group.label && <span className="admin-menu-label admin-sidebar-copy">{group.label}</span>}
                {items.map((item) => {
                  const Icon = item.icon;
                  const isActive = activeItem === item.id;
                  return (
                    <button type="button" key={item.id} onClick={() => handleItemClick(item)} className={isActive ? 'is-active' : ''} aria-current={isActive ? 'page' : undefined} title={isCollapsed ? item.label : undefined}>
                      <Icon size={19} />
                      <span className="admin-sidebar-copy">{item.label}</span>
                    </button>
                  );
                })}
              </div>
            );
          })}
          {filteredItems.length === 0 && <span className="admin-menu-empty admin-sidebar-copy">Nenhum item encontrado.</span>}
        </nav>

        <div className="admin-sidebar-footer">
          <div className="admin-user-card">
            <span className="admin-avatar" aria-hidden="true">{adminNome.substring(0, 2).toUpperCase()}</span>
            <div className="admin-sidebar-copy">
              <strong title={adminNome}>{adminNome}</strong>
              {adminCargo && <small>{adminCargo}</small>}
            </div>
          </div>
          <button type="button" className="admin-logout" onClick={handleLogout} title="Encerrar sessão" aria-label="Encerrar sessão">
            <LogOut size={18} />
          </button>
        </div>
      </aside>
    </>
  );
}

export default AdminSidebar;
