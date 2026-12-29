// Template 18: ParObjResolver — resolve McParametricObject from McObject
// Source: ParObjResolver.cs (ImportMCObjData)

using Multicad;
using Multicad.Objects;
using System.Reflection;

namespace MyPlugin.SpdsParams
{
    /// <summary>
    /// Универсальное получение McParametricObject:
    /// 1) direct cast
    /// 3) reflection ParamObj property
    /// </summary>
    public static class ParObjResolver
    {
        private const string ParamObjPropertyName = "ParamObj";
        private static readonly Dictionary<Type, PropertyInfo?> ParamObjCache = new();

        public static bool TryGetParametricObject(McObject? obj, out McParametricObject? parametricObject)
        {
            parametricObject = null;
            if (obj == null) return false;

            if (obj is McParametricObject direct)
            {
                parametricObject = direct;
                return true;
            }

            if (TryGetParamObjViaReflection(obj, out parametricObject))
                return parametricObject != null;

            return false;
        }

        private static bool TryGetParamObjViaReflection(McObject obj, out McParametricObject? result)
        {
            result = null;
            Type type = obj.GetType();

            if (!ParamObjCache.TryGetValue(type, out PropertyInfo? prop))
            {
                prop = type.GetProperty(ParamObjPropertyName, BindingFlags.Public | BindingFlags.Instance);
                ParamObjCache[type] = prop;
            }

            if (prop == null) return false;
            result = prop.GetValue(obj) as McParametricObject;
            return result != null;
        }

        /// <summary>
        /// Чтение Public-параметра через resolver.
        /// </summary>
        public static string? GetPublicParam(McObject obj, string paramName)
        {
            if (!TryGetParametricObject(obj, out McParametricObject? par) || par == null)
                return null;
            return par.Public.GetOrCreate(paramName).Value?.ToString();
        }
    }
}
