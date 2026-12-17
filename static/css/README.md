# Sistema de Diseño CSS - Germinare

## 📋 Resumen de la Refactorización

Este documento describe el sistema de diseño CSS modular creado para la aplicación Germinare.

---

## 🗂️ Estructura de Archivos CSS

### **1. base.css** (135 líneas)
**Propósito**: Fundamentos del sistema de diseño

**Contenido**:
- Variables CSS (`:root`)
  - Colores: `--primary-color`, `--secondary-color`, `--success-color`, `--error-color`
  - Espaciado: `--spacing-xs` hasta `--spacing-xl`
  - Sombras: `--shadow-sm`, `--shadow-md`, `--shadow-lg`
  - Border radius: `--radius-sm`, `--radius-md`, `--radius-lg`
- Reset universal (`*` selector)
- Clases de utilidad:
  - `.text-center`, `.text-left`, `.text-right`
  - `.flex-center`, `.flex-between`
  - `.mt-sm`, `.mt-md`, `.mt-lg` (margin-top)
  - `.d-none`, `.d-block`

**Uso**: Importar primero en todas las páginas

---

### **2. forms.css** (165 líneas)
**Propósito**: Sistema de formularios reutilizables

**Componentes**:
- `.form-control` - Input base con estados focus/error/disabled
- `.form-group` - Contenedor de campo con label
- `.form-row` - Grid de 2 columnas para formularios
- `.errorlist` - Lista de errores de validación
- `.form-check` - Checkboxes y radios estilizados
- `.help-text` - Texto de ayuda

**Usado en**: `login.html`, `registro.html`, formularios de turnos

---

### **3. buttons.css** (148 líneas)
**Propósito**: Sistema de botones con variantes

**Variantes**:
- `.btn` - Botón base
- `.btn-primary` - Gradiente púrpura (acción principal)
- `.btn-secondary` - Gradiente rosa (acción secundaria)
- `.btn-success` - Verde (confirmación)
- `.btn-outline` - Botón con borde
- `.btn-ghost` - Botón transparente

**Modificadores**:
- `.btn-sm`, `.btn-lg` - Tamaños
- `.btn-block` - Ancho completo
- `.loading` - Estado de carga con spinner

**Features**:
- `.btn-group` - Grupo de botones
- `.btn-icon` - Botón con icono

**Usado en**: Todas las páginas

---

### **4. cards.css** (196 líneas)
**Propósito**: Sistema de tarjetas y contenedores

**Componentes**:
- `.card` - Tarjeta base
- `.info-card` - Tarjeta con información estructurada
- `.action-card` - Tarjeta clickeable (ej: Por Médico/Horario)
- `.empty-state` - Estado vacío con icono
- `.info-section` - Sección con título
- `.info-grid` - Grid 2 columnas para info-label/info-value

**Usado en**: `dashboard.html`, `turnos.html`, `historia_clinica.html`

---

### **5. alerts.css** (158 líneas)
**Propósito**: Sistema de mensajes y alertas

**Variantes**:
- `.alert-success` - Verde con icono ✓
- `.alert-error` - Rojo con icono ✕
- `.alert-warning` - Amarillo con icono ⚠
- `.alert-info` - Azul con icono ⓘ

**Features**:
- Iconos automáticos con `::before`
- `.alert-dismissible` - Con botón cerrar
- Animación `slideDown`
- `.badge` - Etiquetas pequeñas
- `.hint` - Tooltips
- `.loading-state`, `.error-state` - Estados de carga/error

**Usado en**: `login.html`, `registro.html`, mensajes Django

---

### **6. layouts.css** (147 líneas)
**Propósito**: Layouts de página completa

**Layouts**:
- **Auth Layout** (Login/Registro):
  - `.auth-layout` - Full height con gradiente
  - `.auth-container` - Caja blanca centrada
  - `.auth-header` - Encabezado con logo
  - `.auth-links` - Enlaces de navegación
  - `.auth-divider` - Separador "o"

- **Landing Layout** (Index):
  - `.landing-layout` - Página de inicio
  - `.landing-container` - Contenedor centrado
  - `.landing-actions` - Botones de acción

**Usado en**: `index.html`, `login.html`, `registro.html`

---

### **7. calendar.css** (263 líneas)
**Propósito**: Sistema de calendario para turnos

**Componentes**:
- `.calendar-container` - Contenedor principal
- `.calendar-header` - Navegación mes/año
- `.calendar-grid` - Grid 7 columnas (días)
- `.calendar-day` - Celda de día
- `.has-turno` - Día con turno reservado
- `.turno-indicator` - Badge con cantidad
- `.calendar-legend` - Leyenda de colores

**Usado en**: `turnos.html`

---

### **8. modal.css** (216 líneas)
**Propósito**: Modales y overlays

**Componentes**:
- `.modal-overlay` - Fondo oscuro
- `.modal-content` - Contenido del modal
- `.modal-header` - Encabezado con título y cerrar
- `.turno-card` - Tarjeta de información de turno
- Animaciones: `fadeIn`, `slideUp`

**Usado en**: `turnos.html`

---

### **9. turnos.css** (154 líneas)
**Propósito**: Estilos específicos de página de turnos

**Componentes**:
- `.action-card` - Tarjetas "Por Médico" / "Por Horario"
- `.info-section` - Secciones de información
- Estilos específicos de la página

**Usado en**: `turnos.html`

---

## 📊 Estadísticas de la Refactorización

### **Archivos Actualizados**:

| Archivo | Antes | Después | Reducción |
|---------|-------|---------|-----------|
| `turnos.html` | 1967 líneas | 1381 líneas | -586 líneas (-30%) |
| `login.html` | ~210 líneas | ~70 líneas | -140 líneas (-67%) |
| `registro.html` | ~350 líneas | ~150 líneas | -200 líneas (-57%) |
| `index.html` | ~100 líneas | ~40 líneas | -60 líneas (-60%) |
| `dashboard.html` | ~150 líneas | ~80 líneas | -70 líneas (-47%) |
| `historia_clinica.html` | ~360 líneas | ~340 líneas | -20 líneas (-6%) |

### **CSS Creado**:
- **9 archivos CSS modulares**
- **~1,586 líneas de CSS reutilizable**
- **Reducción total**: ~1,076 líneas de código eliminadas

---

## 🎨 Paleta de Colores

```css
/* Primario - Gradiente Púrpura */
--primary-start: #667eea;
--primary-end: #764ba2;

/* Secundario - Gradiente Rosa */
--secondary-start: #f093fb;
--secondary-end: #f5576c;

/* Estados */
--success-color: #52c41a;  /* Verde */
--error-color: #e74c3c;    /* Rojo */
--warning-color: #faad14;  /* Amarillo */
--info-color: #1890ff;     /* Azul */

/* Neutrales */
--gray-50: #fafafa;
--gray-100: #f5f5f5;
--gray-200: #e0e0e0;
--gray-500: #888;
--gray-700: #555;
--gray-900: #333;
```

---

## 📱 Responsive Design

Todos los componentes son responsive con breakpoints:

- **Mobile**: < 768px
- **Tablet**: 768px - 1024px
- **Desktop**: > 1024px

Ejemplos:
- `.form-row` pasa de 2 columnas a 1 en mobile
- `.calendar-grid` ajusta tamaño de celdas
- `.auth-container` reduce padding en mobile

---

## 🚀 Guía de Uso

### **Para nuevas páginas autenticadas**:
```django
{% extends 'base.html' %}
{% block extra_css %}
  <!-- CSS específico de la página si necesario -->
{% endblock %}
```
Ya tendrás: `base.css`, `buttons.css`, `forms.css`, `cards.css`, `alerts.css`

### **Para páginas de auth (login/registro)**:
```django
{% load static %}
<link rel="stylesheet" href="{% static 'css/base.css' %}">
<link rel="stylesheet" href="{% static 'css/buttons.css' %}">
<link rel="stylesheet" href="{% static 'css/forms.css' %}">
<link rel="stylesheet" href="{% static 'css/alerts.css' %}">
<link rel="stylesheet" href="{% static 'css/layouts.css' %}">
```

### **Ejemplo de formulario**:
```html
<form method="post">
  <div class="form-group">
    <label for="email">Email</label>
    <input type="email" class="form-control" id="email" name="email">
  </div>
  
  <button type="submit" class="btn btn-primary btn-block">Enviar</button>
</form>
```

### **Ejemplo de card**:
```html
<div class="info-card">
  <div class="card-header">
    <h2>Mis Datos</h2>
  </div>
  <div class="info-grid">
    <div class="info-item">
      <span class="info-label">Nombre</span>
      <span class="info-value">{{ paciente.nombre }}</span>
    </div>
  </div>
</div>
```

---

## ✅ Beneficios

1. **Mantenibilidad**: Cambiar un color o estilo se hace en un solo lugar
2. **Consistencia**: Todos los botones, forms y cards se ven iguales
3. **Performance**: CSS cacheado por el navegador, no se repite en cada página
4. **Escalabilidad**: Fácil agregar nuevos componentes siguiendo el mismo patrón
5. **DX (Developer Experience)**: Clases semánticas fáciles de recordar

---

## 🔮 Próximos Pasos

- [ ] Agregar modo oscuro (dark mode)
- [ ] Crear componentes para tablas (`.table`)
- [ ] Sistema de navegación breadcrumbs
- [ ] Animaciones más avanzadas
- [ ] Tema personalizable con CSS variables

---

## 📝 Notas

- Todos los archivos CSS usan **CSS variables** para consistencia
- Metodología similar a **BEM** (Block Element Modifier)
- Mobile-first: diseño pensado primero para móvil
- Compatible con Django templates y `{% static %}`
- Sin dependencias externas (Bootstrap, Tailwind, etc.)

---

**Fecha de creación**: Enero 2025  
**Última actualización**: Enero 2025  
**Versión**: 1.0.0
