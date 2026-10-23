local all_amulet = {"amulet","blueamulet","purpleamulet","orangeamulet","greenamulet","yellowamulet"}

for _, name in ipairs(all_amulet) do
    AddPrefabPostInit(name, function(inst)
        if not GLOBAL.TheWorld.ismastersim then
            return
        end

        if inst.components.finiteuses then
            inst.components.finiteuses:SetMaxUses(math.huge)
            inst.components.finiteuses:SetUses(math.huge)
            inst.components.finiteuses.Use = function() end
        end

        if inst.components.fueled then
            inst.components.fueled:StopConsuming()
            inst.components.fueled.rate = 0
            inst.components.fueled:SetDepletedFn(nil)
            inst.components.fueled.DoDelta = function() end      -- 防freezefn扣燃料
            inst.components.fueled.accepting = false              -- 防黄护符塞噩梦燃料
        end
    end)
end
