#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Process Discovery: восстановление бизнес-процесса по журналу событий.
Запуск: python3 analyze.py
"""

import pandas as pd
from collections import Counter
from itertools import groupby
import os

# Путь к папке с CSV — замени на реальный из вывода find
DATA_DIR = '/home/makar/practica/keys2'

df = pd.read_csv(os.path.join(DATA_DIR, 'students.csv'), encoding='utf-8-sig', sep=',')

print(f"Всего строк в журнале: {len(df)}")
print(f"Всего экземпляров процесса: {df['ProcessInstanceId'].nunique()}")

# ===== 2. Сортировка внутри каждого экземпляра =====
# ВАЖНО: сортируем по числовому EventIndex, а не по Timestamp!
df = df.sort_values(['ProcessInstanceId', 'EventIndex'])

# ===== 3. Базовая статистика по активностям =====
# Считаем только человеческие задания (task_completed) — это реальные шаги
human_tasks = df[df['EventType'] == 'task_completed'].copy()

print("\n=== ЧАСТОТА АКТИВНОСТЕЙ ===")
activity_counts = human_tasks['ActivityName'].value_counts()
print(activity_counts.to_string())

# ===== 4. Первые и последние активности в каждом экземпляре =====
# Группируем по экземпляру, сохраняя порядок по EventIndex
instances = df.groupby('ProcessInstanceId', sort=False)

starts = []
ends = []
for pid, group in instances:
    # Пропускаем автоматические границы, ищем первую/последнюю человеческую активность
    human = group[group['EventType'] == 'task_completed']
    if not human.empty:
        starts.append(human.iloc[0]['ActivityName'])
        ends.append(human.iloc[-1]['ActivityName'])

print("\n=== НАЧАЛА ПРОЦЕССА ===")
for name, cnt in Counter(starts).most_common():
    print(f"  {name}: {cnt}")

print("\n=== ОКОНЧАНИЯ ПРОЦЕССА ===")
for name, cnt in Counter(ends).most_common():
    print(f"  {name}: {cnt}")

# ===== 5. Граф непосредственно следующих действий (DFG) =====
# Переходы считаем между соседними task_completed внутри экземпляра
transitions = []
for pid, group in instances:
    human = group[group['EventType'] == 'task_completed']['ActivityName'].tolist()
    for src, tgt in zip(human, human[1:]):
        transitions.append((src, tgt))

print("\n=== ТОП-20 ПЕРЕХОДОВ ===")
trans_counter = Counter(transitions)
for (src, tgt), cnt in trans_counter.most_common(20):
    print(f"  {src} -> {tgt}: {cnt}")

# Сохраняем CSV переходов для сдачи
trans_df = pd.DataFrame(transitions, columns=['SourceActivity', 'TargetActivity'])
trans_unique = trans_df.value_counts().reset_index(name='Count')
trans_unique.to_csv(os.path.join(DATA_DIR, 'student_transitions.csv'), index=False, encoding='utf-8')
print("\n[OK] Сохранён student_transitions.csv")

# ===== 6. Полные варианты (маршруты) =====
variants = []
for pid, group in instances:
    route = group[group['EventType'] == 'task_completed']['ActivityName'].tolist()
    variants.append(' > '.join(route))

variant_counts = Counter(variants)
total_cases = len(variants)

print(f"\n=== ВАРИАНТЫ МАРШРУТОВ (всего уникальных: {len(variant_counts)}) ===")
# Топ-15 самых частых
for route, cnt in variant_counts.most_common(15):
    share = cnt / total_cases
    print(f"  [{cnt:>4} | {share:.1%}] {route}")

# Сохраняем таблицу вариантов для сдачи
variants_df = pd.DataFrame([
    {
        'Variant': f"V{i+1}",
        'Route': route,
        'NumberOfCases': cnt,
        'Share': round(cnt / total_cases, 4)
    }
    for i, (route, cnt) in enumerate(variant_counts.most_common())
])
variants_df.to_csv(os.path.join(DATA_DIR, 'variants_table.csv'), index=False, encoding='utf-8')
print("\n[OK] Сохранён variants_table.csv")

# ===== 7. Возвраты (повторы активностей внутри одного экземпляра) =====
print("\n=== ПРИМЕРЫ ВОЗВРАТОВ ===")
loops_found = 0
for pid, group in instances:
    route = group[group['EventType'] == 'task_completed']['ActivityName'].tolist()
    if len(route) != len(set(route)):
        loops_found += 1
        if loops_found <= 5:  # покажем первые 5 примеров
            print(f"  Экземпляр {pid}: {' > '.join(route)}")
print(f"Всего экземпляров с повторами активностей: {loops_found}")

# ===== 8. Сводка для отчёта =====
print("\n" + "="*60)
print("СВОДКА ДЛЯ ОТЧЁТА")
print("="*60)
print(f"• Экземпляров всего: {total_cases}")
print(f"• Уникальных активностей: {human_tasks['ActivityName'].nunique()}")
print(f"• Уникальных вариантов маршрутов: {len(variant_counts)}")
print(f"• Экземпляров с возвратами: {loops_found} ({loops_found/total_cases:.1%})")
print(f"• Уникальных переходов: {len(trans_counter)}")
print(f"• Самый частый вариант: {variant_counts.most_common(1)[0][1]} случаев "
      f"({variant_counts.most_common(1)[0][1]/total_cases:.1%})")