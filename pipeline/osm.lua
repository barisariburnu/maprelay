-- MapRelay's own osm2pgsql flex schema. No pgsql-output or external basemap schema.
local schema = os.getenv('OSM_SCHEMA') or 'maprelay'
local function columns()
    return {
        {column='name',type='text'}, {column='kind',type='text'},
        {column='category',type='text'}, {column='ref',type='text'},
        {column='rank',type='int'}, {column='area',type='real'},
        {column='geom3857',type='geometry',projection=3857,not_null=true}
    }
end
local tables={}
for _,name in ipairs({'landcover','water','buildings'}) do
    tables[name]=osm2pgsql.define_area_table(name,columns(),{schema=schema})
end
for _,name in ipairs({'roads','waterways','railways'}) do
    tables[name]=osm2pgsql.define_way_table(name,columns(),{schema=schema})
end
for _,name in ipairs({'places','poi'}) do
    tables[name]=osm2pgsql.define_node_table(name,columns(),{schema=schema})
end
local ranks={city=1,town=2,village=3,suburb=4,neighbourhood=5,hamlet=6}
local landuses={forest='forest',grass='green',meadow='green',recreation_ground='green',farmland='agriculture',farmyard='agriculture',orchard='agriculture',vineyard='agriculture',industrial='industrial',commercial='residential',retail='residential',residential='residential',military='military',quarry='bare'}
local naturals={wood='forest',scrub='green',heath='green',grassland='green',wetland='wetland',sand='bare',beach='bare',bare_rock='bare'}
local function insert(name,object,geometry,kind,category,rank)
    if geometry:is_null() then return end
    tables[name]:insert({name=object.tags.name or object.tags['name:en'],kind=kind,category=category,ref=object.tags.ref,rank=rank,area=geometry:transform(3857):area(),geom3857=geometry})
end
local function polygon(object)
    local t=object.tags
    if t.area=='no' then return end
    local name,category,kind
    if t.building and t.building~='no' then name='buildings';kind=t.building
    elseif t.natural=='water' or t.water or t.waterway=='riverbank' or t.landuse=='reservoir' or t.landuse=='basin' then name='water';kind=t.water or t.waterway or t.natural or t.landuse
    else
        category=landuses[t.landuse] or naturals[t.natural]
        if t.leisure=='park' or t.leisure=='garden' or t.leisure=='pitch' then category='green' end
        if category then name='landcover';kind=t.landuse or t.natural or t.leisure end
    end
    if name then insert(name,object,object:as_multipolygon(),kind,category) end
end
function osm2pgsql.process_node(object)
    local t=object.tags
    if ranks[t.place] and (t.name or t['name:en']) then insert('places',object,object:as_point(),t.place,nil,ranks[t.place]) end
    if (t.amenity or t.tourism or t.shop) and (t.name or t['name:en']) then insert('poi',object,object:as_point(),t.amenity or t.tourism or t.shop) end
end
function osm2pgsql.process_way(object)
    local t=object.tags
    if t.highway then
        local kind=t.highway:gsub('_link$','')
        local category=kind
        if kind=='tertiary' then category='secondary'
        elseif kind=='residential' or kind=='unclassified' or kind=='living_street' or kind=='pedestrian' then category='street'
        elseif kind~='motorway' and kind~='trunk' and kind~='primary' and kind~='secondary' and kind~='service' then category='path' end
        insert('roads',object,object:as_linestring(),t.highway,category)
    end
    if t.waterway and t.waterway~='riverbank' then insert('waterways',object,object:as_linestring(),t.waterway) end
    if t.railway=='rail' or t.railway=='light_rail' or t.railway=='tram' or t.railway=='subway' then insert('railways',object,object:as_linestring(),t.railway) end
    if object.is_closed then polygon(object) end
end
function osm2pgsql.process_relation(object)
    if object.tags.type=='multipolygon' then polygon(object) end
end
