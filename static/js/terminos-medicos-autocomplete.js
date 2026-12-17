/**
 * Autocompletado de Términos Médicos CIE-10
 * 
 * Este módulo proporciona funcionalidad de autocompletado para campos de texto
 * que requieren términos médicos basados en el estándar CIE-10.
 */

class TerminosMedicosAutocomplete {
    constructor(inputElement, options = {}) {
        this.input = inputElement;
        this.options = {
            minLength: 3,           // Caracteres mínimos para iniciar búsqueda
            maxResults: 10,         // Máximo de resultados a mostrar
            debounceDelay: 300,     // Delay en ms antes de buscar (evitar muchas peticiones)
            apiUrl: '/api/terminos-medicos/',
            placeholder: 'Escriba al menos 3 caracteres para buscar...',
            noResultsText: 'No se encontraron términos médicos',
            loadingText: 'Buscando...',
            ...options
        };
        
        this.resultsContainer = null;
        this.debounceTimer = null;
        this.currentFocus = -1;
        
        this.init();
    }
    
    init() {
        // Crear contenedor de resultados
        this.createResultsContainer();
        
        // Agregar eventos al input
        this.input.addEventListener('input', this.handleInput.bind(this));
        this.input.addEventListener('keydown', this.handleKeydown.bind(this));
        this.input.addEventListener('focus', this.handleFocus.bind(this));
        
        // Cerrar resultados al hacer click fuera
        document.addEventListener('click', (e) => {
            if (!this.input.contains(e.target) && !this.resultsContainer.contains(e.target)) {
                this.hideResults();
            }
        });
    }
    
    createResultsContainer() {
        this.resultsContainer = document.createElement('div');
        this.resultsContainer.className = 'terminos-autocomplete-results';
        this.resultsContainer.style.display = 'none';
        
        // Insertar después del input
        this.input.parentNode.style.position = 'relative';
        this.input.parentNode.insertBefore(this.resultsContainer, this.input.nextSibling);
    }
    
    handleInput(e) {
        const value = e.target.value.trim();
        
        // Limpiar timer anterior
        clearTimeout(this.debounceTimer);
        
        if (value.length < this.options.minLength) {
            this.hideResults();
            return;
        }
        
        // Esperar antes de buscar (debounce)
        this.debounceTimer = setTimeout(() => {
            this.search(value);
        }, this.options.debounceDelay);
    }
    
    handleKeydown(e) {
        const items = this.resultsContainer.querySelectorAll('.autocomplete-item');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            this.currentFocus++;
            this.setActive(items);
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            this.currentFocus--;
            this.setActive(items);
        } else if (e.key === 'Enter') {
            e.preventDefault();
            if (this.currentFocus > -1 && items[this.currentFocus]) {
                items[this.currentFocus].click();
            }
        } else if (e.key === 'Escape') {
            this.hideResults();
        }
    }
    
    handleFocus(e) {
        const value = e.target.value.trim();
        if (value.length >= this.options.minLength) {
            // Si ya hay resultados, mostrarlos
            if (this.resultsContainer.children.length > 0) {
                this.showResults();
            }
        }
    }
    
    setActive(items) {
        if (!items.length) return;
        
        // Remover clase activa de todos
        items.forEach(item => item.classList.remove('autocomplete-active'));
        
        // Ajustar índice
        if (this.currentFocus >= items.length) this.currentFocus = 0;
        if (this.currentFocus < 0) this.currentFocus = items.length - 1;
        
        // Agregar clase activa al actual
        items[this.currentFocus].classList.add('autocomplete-active');
        items[this.currentFocus].scrollIntoView({ block: 'nearest' });
    }
    
    async search(query) {
        this.showLoading();
        
        try {
            const url = new URL(this.options.apiUrl, window.location.origin);
            url.searchParams.append('q', query);
            url.searchParams.append('limit', this.options.maxResults);
            
            const response = await fetch(url);
            const data = await response.json();
            
            if (response.ok && data.rows) {
                this.displayResults(data.rows);
            } else {
                this.showError(data.error || 'Error al buscar términos médicos');
            }
        } catch (error) {
            console.error('Error en búsqueda de términos médicos:', error);
            this.showError('Error de conexión');
        }
    }
    
    showLoading() {
        this.resultsContainer.innerHTML = `
            <div class="autocomplete-loading">
                ${this.options.loadingText}
            </div>
        `;
        this.showResults();
    }
    
    displayResults(results) {
        this.currentFocus = -1;
        
        if (!results || results.length === 0) {
            this.resultsContainer.innerHTML = `
                <div class="autocomplete-no-results">
                    ${this.options.noResultsText}
                </div>
            `;
            this.showResults();
            return;
        }
        
        this.resultsContainer.innerHTML = '';
        
        results.forEach(result => {
            const item = document.createElement('div');
            item.className = 'autocomplete-item';
            item.textContent = result.descripcion;
            
            item.addEventListener('click', () => {
                this.selectItem(result.descripcion);
            });
            
            this.resultsContainer.appendChild(item);
        });
        
        this.showResults();
    }
    
    showError(message) {
        this.resultsContainer.innerHTML = `
            <div class="autocomplete-error">
                ${message}
            </div>
        `;
        this.showResults();
    }
    
    selectItem(value) {
        this.input.value = value;
        this.hideResults();
        
        // Disparar evento change
        this.input.dispatchEvent(new Event('change', { bubbles: true }));
    }
    
    showResults() {
        this.resultsContainer.style.display = 'block';
    }
    
    hideResults() {
        this.resultsContainer.style.display = 'none';
        this.currentFocus = -1;
    }
}

// Función helper para inicializar autocompletado en múltiples campos
function initTerminosMedicosAutocomplete(selector, options = {}) {
    const elements = document.querySelectorAll(selector);
    const instances = [];
    
    elements.forEach(element => {
        instances.push(new TerminosMedicosAutocomplete(element, options));
    });
    
    return instances;
}

// Exportar para uso global
window.TerminosMedicosAutocomplete = TerminosMedicosAutocomplete;
window.initTerminosMedicosAutocomplete = initTerminosMedicosAutocomplete;
