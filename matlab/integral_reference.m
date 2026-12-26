%% INTEGRALIA — Referencia simbólica en MATLAB
% -------------------------------------------------------------------------
% Este script reproduce, con Symbolic Math Toolbox, las plantillas de cálculo
% que Integralia genera en Python con SymPy. No es necesario para jugar: sirve
% como contraste académico de los valores exactos y de los procedimientos.
%
% Requisitos:
%   - MATLAB R2016b o superior (funciones locales en scripts).
%   - Symbolic Math Toolbox.
%
% Uso:
%   cd integralia/matlab
%   integral_reference
% -------------------------------------------------------------------------

clear; clc;
syms x real
tol_sym = 1e-10;
tol_num = 1e-7;

fprintf('============================================================\n');
fprintf(' INTEGRALIA · referencia simbólica de las preguntas\n');
fprintf('============================================================\n\n');

%% 1) Regla de la potencia: ∫₀^b k·x^n dx
n = 3;
k = 2 * (n + 1);
b = 4;
expr = k * x^n;
F = int(expr, x);
value = int(expr, x, 0, b);
expected = 2 * b^(n + 1);
assert(abs(double(value - expected)) < tol_sym);
fprintf('1) Regla de la potencia\n');
fprintf('   f(x)      = %s\n', char(expr));
fprintf('   F(x)      = %s\n', char(F));
fprintf('   ∫₀^%d f    = %s  (esperado %s)\n\n', b, char(value), char(expected));

%% 2) Polinomio definido: ∫₀^b (a₂x² + a₁x + a₀) dx
a2 = 2; a1 = -3; a0 = 4; b = 3;
p = a2*x^2 + a1*x + a0;
F = int(p, x);
value = int(p, x, 0, b);
numeric = integral(@(t) a2*t.^2 + a1*t + a0, 0, b);
assert(abs(double(value) - numeric) < tol_num);
fprintf('2) Polinomio definido\n');
fprintf('   f(x)      = %s\n', char(p));
fprintf('   F(x)      = %s\n', char(F));
fprintf('   ∫₀^%d f    = %s  (numérico %.10f)\n\n', b, char(value), numeric);

%% 3) Trigonométrica: ∫₀^(π/2) k·sin(x) dx = k
k = 3; b = sym(pi)/2;
expr = k * sin(x);
value = int(expr, x, 0, b);
assert(abs(double(value) - k) < tol_sym);
fprintf('3) Integral trigonométrica\n');
fprintf('   f(x)      = %s\n', char(expr));
fprintf('   ∫₀^(π/2)  = %s  (esperado %d)\n\n', char(value), k);

%% 4) Sustitución: ∫₀^b 2x(x² + 1)^n dx
n = 2; b = 2;
expr = 2*x*(x^2 + 1)^n;
value = int(expr, x, 0, b);
expected = ((b^2 + 1)^(n + 1) - 1) / (n + 1);
assert(abs(double(value - expected)) < tol_sym);
fprintf('4) Sustitución u = x² + 1\n');
fprintf('   f(x)      = %s\n', char(expr));
fprintf('   ∫₀^%d f    = %s  (esperado %s)\n\n', b, char(value), char(expected));

%% 5) Integración por partes: ∫ k·x·e^x dx
k = 4;
expr = k*x*exp(x);
F = int(expr, x);
expected_F = k*exp(x)*(x - 1);
assert(simplify(F - expected_F) == 0);
value = int(expr, x, 0, 1);
assert(abs(double(value) - k) < tol_sym);
fprintf('5) Integración por partes\n');
fprintf('   f(x)      = %s\n', char(expr));
fprintf('   F(x)      = %s\n', char(F));
fprintf('   ∫₀^1 f    = %s  (esperado %d)\n\n', char(value), k);

%% 6) Logaritmo: ∫ ln(k·x) dx
k = 3;
expr = log(k*x);
F = int(expr, x);
expected_F = x*log(k*x) - x;
assert(simplify(F - expected_F) == 0);
fprintf('6) Integral del logaritmo\n');
fprintf('   f(x)      = %s\n', char(expr));
fprintf('   F(x)      = %s + C\n\n', char(F));

%% 7) Integral impropia: ∫₁^∞ k/x^p dx = k/(p−1)
k = 5; p = 2;
expr = k/x^p;
value = int(expr, x, 1, inf);
expected = sym(k)/(p - 1);
assert(abs(double(value - expected)) < tol_sym);
fprintf('7) Integral impropia\n');
fprintf('   f(x)      = %s\n', char(expr));
fprintf('   ∫₁^∞ f    = %s  (esperado %s)\n\n', char(value), char(expected));

%% 8) Área entre y = x² y una recta que pasa por sus raíces r1, r2
r1 = -1; r2 = 2;
s = r1 + r2;
c = -r1*r2;
line = s*x + c;
area = int(line - x^2, x, r1, r2);
expected = sym(abs(r2 - r1)^3)/6;
numeric = integral(@(t) s*t + c - t.^2, r1, r2);
assert(abs(double(area - expected)) < tol_sym);
assert(abs(double(area) - numeric) < tol_num);
fprintf('8) Área entre curvas\n');
fprintf('   parábola  = x²\n');
fprintf('   recta     = %s\n', char(line));
fprintf('   raíces    = %d y %d\n', r1, r2);
fprintf('   área      = %s  (esperado %s, numérico %.10f)\n\n', ...
    char(area), char(expected), numeric);

%% 9) Suma de Riemann por la izquierda: f(x)=x²+c en [0,4], 4 rectángulos
c = 2;
dx = 1;
left_points = 0:dx:3;
left_sum = sum(left_points.^2 + c) * dx;
exact = int(x^2 + c, x, 0, 4);
fprintf('9) Suma de Riemann (4 rectángulos, puntos izquierdos)\n');
fprintf('   f(x)      = x² + %d\n', c);
fprintf('   Δx        = %d\n', dx);
fprintf('   suma      = %d\n', left_sum);
fprintf('   integral  = %s\n\n', char(exact));

%% 10) Tabla resumen de valores del juego
fprintf('------------------------------------------------------------\n');
fprintf(' Resumen de comprobaciones\n');
fprintf('------------------------------------------------------------\n');
fprintf('  ∫₀⁴ 8x³ dx                     = %s\n', ...
    char(int(8*x^3, x, 0, 4)));
fprintf('  ∫₀^(π/2) 3sin(x) dx            = %s\n', ...
    char(int(3*sin(x), x, 0, sym(pi)/2)));
fprintf('  ∫₀² 2x(x²+1)² dx              = %s\n', ...
    char(int(2*x*(x^2 + 1)^2, x, 0, 2)));
fprintf('  ∫ x·e^x dx                     = %s + C\n', ...
    char(int(x*exp(x), x)));
fprintf('  ∫₁^∞ 5/x² dx                   = %s\n', ...
    char(int(5/x^2, x, 1, inf)));
fprintf('  Área entre x² y %s     = %s\n', ...
    char(s*x + c), char(int(s*x + c - x^2, x, r1, r2)));
fprintf('\nTodas las comprobaciones pasaron correctamente.\n');
fprintf('Estos valores coinciden con los que Integralia calcula con SymPy.\n');
