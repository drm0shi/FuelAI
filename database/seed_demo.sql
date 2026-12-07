INSERT INTO departamentos(nombre,codigo) VALUES
('La Paz','LPZ'),('Cochabamba','CBB'),('Santa Cruz','SCZ'),('Oruro','ORU'),('Potosí','PTS'),
('Chuquisaca','CHQ'),('Tarija','TJA'),('Beni','BEN'),('Pando','PAN')
ON CONFLICT DO NOTHING;
INSERT INTO municipios(departamento_id,nombre)
SELECT d.id,v.nombre FROM departamentos d JOIN (VALUES
('La Paz','La Paz'),('Cochabamba','Cochabamba'),('Santa Cruz','Santa Cruz de la Sierra'),
('Oruro','Oruro'),('Potosí','Potosí'),('Chuquisaca','Sucre'),('Tarija','Tarija'),('Beni','Trinidad'),('Pando','Cobija')
) AS v(dep,nombre) ON d.nombre=v.dep ON CONFLICT DO NOTHING;
INSERT INTO combustibles(codigo,nombre,unidad) VALUES
('GASOLINA','Gasolina','L'),('DIESEL','Diésel','L'),('GLP','Gas Licuado de Petróleo','garrafa'),('GNV','Gas Natural Vehicular','m3')
ON CONFLICT DO NOTHING;
INSERT INTO estaciones(codigo,nombre,municipio_id)
SELECT 'DEMO-'||d.codigo, 'Estación demostrativa '||d.nombre, m.id
FROM departamentos d JOIN municipios m ON m.departamento_id=d.id
ON CONFLICT DO NOTHING;
INSERT INTO origenes_abastecimiento(codigo,nombre,tipo)
VALUES ('ORIGEN-DEMO-01','Origen agregado de demostración','AGREGADO')
ON CONFLICT DO NOTHING;
INSERT INTO inventarios(entidad_tipo,entidad_id,combustible_id,fecha_observacion,cantidad,es_ultimo,fuente,es_sintetico)
SELECT 'ESTACION',e.id,c.id,NOW(), CASE c.codigo WHEN 'GASOLINA' THEN 12000 WHEN 'DIESEL' THEN 10000 WHEN 'GLP' THEN 1800 ELSE 9000 END,
TRUE,'SEED SINTÉTICO',TRUE FROM estaciones e CROSS JOIN combustibles c
WHERE NOT EXISTS (SELECT 1 FROM inventarios i WHERE i.entidad_tipo='ESTACION' AND i.entidad_id=e.id AND i.combustible_id=c.id AND i.es_ultimo=TRUE);
INSERT INTO demanda_historica(estacion_id,combustible_id,fecha,cantidad,unidad,fuente,calidad,es_sintetico)
SELECT e.id,c.id,CURRENT_DATE - g.day,
CASE c.codigo WHEN 'GASOLINA' THEN 2300 + (g.day%5)*70 WHEN 'DIESEL' THEN 1900 + (g.day%6)*90
WHEN 'GLP' THEN 180 + (g.day%4)*12 ELSE 1500 + (g.day%7)*55 END,
c.unidad,'SEED SINTÉTICO','SINTÉTICA',TRUE
FROM estaciones e CROSS JOIN combustibles c CROSS JOIN generate_series(1,35) AS g(day)
ON CONFLICT DO NOTHING;
