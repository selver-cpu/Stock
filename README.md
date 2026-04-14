# Menaxhimi Stokut - Puntori

Aplikacion i thjeshtë për menaxhimin e stokut të materialeve në puntorë.

## Karakteristikat
- Skanim barkodi me tastierë
- Regjistrim automatik i përdorimit
- Njoftim kur stoku është i ulët
- Gjenerim liste porosish
- Database lokal (SQLite)

## Si të përdoret

### 1. Nisni aplikacionin
```bash
./start.sh
```
ose
```bash
python3 stock_manager.py
```

### 2. Shtoni materialet
- Klikoni "Shto Material"
- Plotësoni emrin, barkodin, sasinë aktuale, sasinë minimale dhe njësinë

### 3. Përdorimi i përditshëm
- Skanoni barkodin e materialit që po përdorni
- Sasia e përdorur regjistrohet automatikisht
- Aplikacioni tregon stokin aktual

### 4. Porositë
- Klikoni "Porositë e nevojshme" për të parë materialet që mungojnë
- Gjeneroni listë porosie me një klik

## Shënim
- Data ruhet në file `stock.db`
- Lista e porosive ruhet në file tekst me datë dhe kohë
