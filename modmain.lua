local all_amulet = {"amulet","blueamulet","purpleamulet","orangeamulet","greenamulet","yellowamulet"}

for _, name in ipairs(all_amulet) do
    AddPrefabPostInit(name, function(inst)
        if not GLOBAL.TheWorld.ismastersim then
            return
        end

        if inst.components.finiteuses then
            local finiteuses = inst.components.finiteuses
            -- Keep the prefab's finite maximum: infinity / infinity becomes NaN.
            -- Ruins chest traps read and write this percentage, so NaN can enter
            -- the player save and prevent the entire inventory from loading.
            local old_setuses = finiteuses.SetUses
            finiteuses.SetUses = function(self, uses)
                if uses ~= uses or uses == math.huge or uses == -math.huge then
                    uses = self.total
                end
                return old_setuses(self, uses)
            end
            finiteuses:SetUses(finiteuses.total)
            finiteuses.Use = function() end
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
