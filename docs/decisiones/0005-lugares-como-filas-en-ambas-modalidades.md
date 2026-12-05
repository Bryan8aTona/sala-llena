# ADR 0005: Lugares como filas en ambas modalidades

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
Hay dos modalidades: lugares numerados en una cuadrícula y entrada general con un cupo de N (RN-9, RN-10). La llegada se registra por lugar (RN-28), incluidas las llegadas parciales, y RN-14 se protege con un índice único por lugar ([ADR 0004](0004-concurrencia-con-bloqueo-por-evento.md)).

## Decisión
En ambas modalidades cada lugar es una fila de `Lugar`. En entrada general se crean N lugares con etiquetas internas «1…N», sin fila ni columna, que quien compra nunca ve. Al apartar una cantidad, el sistema asigna los lugares libres de menor número. Subir el cupo crea lugares; bajarlo desactiva lugares libres (RN-11).

## Alternativas descartadas
- Un contador de cupo con «lugares ocupados = suma de cantidades»: obliga a una segunda forma de calcular ocupación, de registrar llegadas parciales y de proteger la concurrencia, y RN-28 deja de ser «por lugar».

## Consecuencias
- Un solo camino para ocupación, precios, llegadas, exportación y concurrencia.
- Más filas en entrada general (N por evento), irrelevante a la escala del brief.
- La interfaz pública de entrada general muestra solo cuántos quedan, nunca las etiquetas.
